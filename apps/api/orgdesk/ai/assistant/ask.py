# SPDX-License-Identifier: AGPL-3.0-only

"""Takes a sentence and answers with events. Their names, data and order are in `docs/design.md` 11.13, "Addresses".

Each kind of sentence is answered by the function that was registered for it:

    async def find(request, body, emit):
        async with aclosing(ask.model(request.user, emit, messages, max_tokens=200, schema=FORM)) as answer:
            async for waiting, piece in answer:
                if waiting:
                    yield waiting
        yield emit("filter", {...})

    ask.register_kind("find", find)

It yields what `emit(name, data)` returns. The event `kind` was sent before it starts, and `done` follows when it ends.
An `AiError` or `OdError` that it raises becomes the event `error`. A kind that has to refuse with a status, before the
stream begins, is a plain function that raises the `OdError` or returns such a generator.
"""

import time
from collections import Counter
from contextlib import aclosing

from asgiref.sync import sync_to_async

from orgdesk.ai import budget, client, config, limits, prompts, sse
from orgdesk.ai.assistant import help, meta, router
from orgdesk.ai.clean import Cleaner
from orgdesk.core import i18n
from orgdesk.core.errors import Conflict, Invalid, OdError

HELP_ANSWER_TOKENS = 150
# What the panel can offer instead of the kind that was taken.
OFFERED = (router.HELP, router.FIND, router.DO)

HANDLERS = {}


def register_kind(name, fn):
    if name not in router.KINDS or name in HANDLERS:
        raise ValueError(f"{name!r} is not one of {router.KINDS} or is registered already")
    HANDLERS[name] = fn


def run(request, body):
    """The events of the answer, for `sse.response`. What cannot be answered is refused here with an OdError."""
    settings = config.get()
    if not settings["enabled"]:
        raise Conflict("ai_off", message_key="ai.ai_off")
    budget.check_sentence(body["text"], settings["context_tokens"])
    kind = router.kind(body["text"], body["mode"], body["where"])
    handler, sent = HANDLERS.get(kind), Counter()

    def emit(name, data):
        sent[name] += 1
        return sse.event(name, data)

    if handler and kind != router.HELP:
        # It is counted when the AI server is asked. A help text alone asks nobody.
        limits.check_hourly(request.user.id, count=False)
    answer = handler and handler(request, body, emit)
    return _events(kind, answer, emit, sent, i18n.locale_of(request.user))


async def _events(kind, answer, emit, sent, locale):
    start, error = time.monotonic(), None
    yield emit("kind", {"kind": kind, "others": [other for other in OFFERED if other != kind]})
    try:
        if not answer:
            raise Invalid("cannot_do_this", message_key="ai.cannot_do_this")
        async with aclosing(answer):
            async for event in answer:
                yield event
    except client.AiError as failed:
        error = Conflict(failed.code, message_key=f"ai.assistant_{failed.code}")
    except OdError as refused:
        error = refused
    if error:
        yield emit("error", {"code": error.code, "message": i18n.t(error.message_key, locale, **error.details)})
    elif not sent["error"]:
        yield emit("done", {"seconds": round(time.monotonic() - start), "steps": sent["step"]})


async def model(user, emit, messages, *, max_tokens, schema=None):
    """Asks the AI server once. Yields `(event, "")` while others are ahead, and then `(None, text)` piece by piece.

    Use it inside `aclosing`, so that the AI server stops when the person goes away. The text is not cleaned yet.
    """
    await sync_to_async(limits.check_hourly)(user.id)
    parallel = (await sync_to_async(config.get)())["parallel"]
    async with aclosing(limits.wait_for_place(user.id, parallel)) as line:
        async for place in line:
            yield emit("waiting", {"position": place}), ""
    pieces = client.stream(messages, max_tokens, schema=schema, extra=client.NO_THINKING)
    async with limits.held(user.id), aclosing(pieces):
        async for piece in pieces:
            yield None, piece


async def written(user, emit, messages, *, max_tokens):
    """The events of an answer that is shown as text: `waiting`, and `delta` with clean text."""
    cleaner, error = Cleaner("\n".join(message["content"] for message in messages)), None
    async with aclosing(model(user, emit, messages, max_tokens=max_tokens)) as answer:
        try:
            async for waiting, piece in answer:
                if waiting:
                    yield waiting
                elif clean := cleaner.feed(piece):
                    yield emit("delta", {"text": clean})
        except client.AiError as failed:
            error = failed
    if clean := cleaner.rest():
        yield emit("delta", {"text": clean})
    if error:
        raise error


def _help(request, body, emit):
    """Shows the help text at once. The model then shortens it, if it is fast or the person asked for that."""
    user, question = request.user, body["text"]
    text, more = help.find(question, i18n.locale_of(user), user)
    if text and body["write"]:
        limits.check_hourly(user.id, count=False)
    is_fast = meta.speed()[0] == "fast" and limits.left_this_hour(user.id) > 0

    async def events():
        if not text:
            yield emit("help", {})
            return
        yield emit("help", {"key": text.key, "title": text.title, "body": text.body, "page": text.page, "more": more})
        if body["write"] or is_fast:
            messages = prompts.answer_from_help(text.title, text.body, question)
            async with aclosing(written(user, emit, messages, max_tokens=HELP_ANSWER_TOKENS)) as answer:
                async for event in answer:
                    yield event

    return events()


register_kind(router.HELP, _help)
