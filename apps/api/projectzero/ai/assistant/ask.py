# SPDX-License-Identifier: AGPL-3.0-only

"""Takes a sentence and answers with events. The tests of this module fix their names, data and order.

Each kind of sentence is answered by the function that was registered for it:

    async def find(request, body, emit):
        async with aclosing(ask.model(request.user, emit, messages, max_tokens=200, schema=FORM)) as answer:
            async for waiting, piece in answer:
                if waiting:
                    yield waiting
        yield emit("filter", {...})

    ask.register_kind("find", find)

It yields what `emit(name, data)` returns. The event `kind` was sent before it starts, and `done` follows when it ends.
An `AiError` or `PzError` that it raises becomes the event `error`. A kind that has to refuse with a status, before the
stream begins, is a plain function that raises the `PzError` or returns such a generator.
"""

import time
from collections import Counter
from contextlib import aclosing

from asgiref.sync import sync_to_async

from projectzero.ai import budget, client, config, limits, prompts, sse
from projectzero.ai.assistant import approvals, help, help_center, intents, meta, router, sight, sources
from projectzero.ai.assistant import request as request_drafts
from projectzero.ai.clean import Cleaner
from projectzero.core import i18n
from projectzero.core.errors import Conflict, Invalid, PzError

HELP_ANSWER_TOKENS = 150
# What the panel can offer instead of the kind that was taken.
OFFERED = (router.HELP, router.FIND, router.DO)

HANDLERS = {}

# What the person wants stands in the first line. Notes that they paste stand below it and may be longer.
LONGEST_SENTENCE = 4000


def register_kind(name, fn):
    if name not in router.KINDS or name in HANDLERS:
        raise ValueError(f"{name!r} is not one of {router.KINDS} or is registered already")
    HANDLERS[name] = fn


def run(request, body):
    """The events of the answer, for `sse.response`. What cannot be answered is refused here with an PzError."""
    settings = config.for_capability("chat")
    if not settings["enabled"]:
        raise Conflict("ai_off", message_key="ai.ai_off")
    budget.check_sentence(body["text"], settings["context_tokens"])
    text, sentence = body["text"], sources.sentence(body)
    if len(sentence) > LONGEST_SENTENCE:
        raise Invalid("text_too_long", message_key="ai.first_line_too_long")
    kind = router.kind(text, body["mode"], body["where"])
    if not body["mode"] and kind != router.HELP and request_drafts.matches(sentence):
        kind = router.DO
    allow_agentic = settings["allow_agentic"]
    others = [other for other in OFFERED if other != kind and (allow_agentic or other != router.DO)]
    handler, sent = HANDLERS.get(kind), Counter()

    def emit(name, data):
        sent[name] += 1
        return sse.event(name, data)

    intent = intents.parse(sentence) if kind == router.DO else None
    if intent and intent[0] == "capabilities":
        choices = meta.available(request.user) if allow_agentic else []
        return _capabilities(kind, others, emit, choices)
    if kind == router.DO and not allow_agentic:
        return _agentic_disabled(kind, others, emit, i18n.locale_of(request.user))
    # These instruction paths already answer locally, including their specific refusal text.
    if not (kind == router.DO and (approvals.matches(text) or router.never(sentence))):
        if request_drafts.blocked_instruction(sentence):
            return _refusal(kind, others, emit, "cannot_do_this", i18n.locale_of(request.user))
        codes = {ref.rsplit("-", 1)[0].upper() for ref in router.ITEM_CODE.findall(text)}
        if codes and not sight.allows_work_references(request.user, codes):
            return _refusal(kind, others, emit, "nothing_found", i18n.locale_of(request.user))
    if intent and intent[0] == "template":
        place = sources.place(request.user, body)
        return _template(kind, others, emit, {**intent[1], "project_id": str(place.id) if place else None})
    if handler and kind != router.HELP:
        # It is counted when the AI server is asked. A help text alone asks nobody.
        limits.check_hourly(request.user.id, count=False)
    answer = handler and handler(request, body, emit)
    return _events(kind, others, answer, emit, sent, i18n.locale_of(request.user))


async def _template(kind, others, emit, fields):
    yield emit("kind", {"kind": kind, "others": others})
    yield emit("template", fields)
    yield emit("done", {"seconds": 0, "steps": 0})


async def _capabilities(kind, others, emit, actions):
    yield emit("kind", {"kind": kind, "others": others})
    yield emit("clarify", {"reason": "capabilities", "actions": actions})
    yield emit("done", {"seconds": 0, "steps": 0})


async def _agentic_disabled(kind, others, emit, locale):
    async for event in _refusal(kind, others, emit, "agentic_disabled", locale):
        yield event


async def _refusal(kind, others, emit, code, locale):
    yield emit("kind", {"kind": kind, "others": others})
    yield emit("error", {"code": code, "message": i18n.t(f"ai.{code}", locale)})


async def _events(kind, others, answer, emit, sent, locale):
    start, error = time.monotonic(), None
    yield emit("kind", {"kind": kind, "others": others})
    try:
        if not answer:
            raise Invalid("cannot_do_this", message_key="ai.cannot_do_this")
        async with aclosing(answer):
            async for event in answer:
                yield event
    except client.AiError as failed:
        error = Conflict(failed.code, message_key=f"ai.assistant_{failed.code}")
    except PzError as refused:
        error = refused
    if error:
        yield emit("error", {"code": error.code, "message": i18n.t(error.message_key, locale, **error.details)})
    elif not sent["error"]:
        yield emit("done", {"seconds": round(time.monotonic() - start), "steps": sent["step"]})


async def model(user, emit, messages, *, max_tokens, schema=None, capability="chat"):
    """Asks the AI server once. Yields `(event, "")` while others are ahead, and then `(None, text)` piece by piece.

    Use it inside `aclosing`, so that the AI server stops when the person goes away. The text is not cleaned yet.
    """
    await sync_to_async(limits.check_hourly)(user.id)
    settings = await sync_to_async(config.for_capability)(capability)
    merged = prompts.with_extra_instructions(messages, capability, settings.get("extra_instructions", ""))
    async with aclosing(limits.wait_for_place(user.id, settings["parallel"])) as line:
        async for place in line:
            yield emit("waiting", {"position": place}), ""
    pieces = client.stream(merged, max_tokens, schema=schema, extra=client.NO_THINKING, settings=settings)
    async with limits.held(user.id), aclosing(pieces):
        async for piece in pieces:
            yield None, piece


async def written(user, emit, messages, *, max_tokens, capability="chat"):
    """The events of an answer that is shown as text: `waiting`, and `delta` with clean text."""
    cleaner, error = Cleaner("\n".join(message["content"] for message in messages)), None
    async with aclosing(model(user, emit, messages, max_tokens=max_tokens, capability=capability)) as answer:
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
    allowed = help_center.open_to(user)
    more = [other for other in more if other["key"] in allowed]
    if text and text.key not in allowed:
        # Who does it is worth knowing. How it is done is not there for them.
        told = {"key": None, "title": text.title, "body": i18n.t("help.for_admins", i18n.locale_of(user)), "page": None}

        async def only_who():
            yield emit("help", {**told, "more": more})

        return only_who()
    if text and body["write"]:
        limits.check_hourly(user.id, count=False)
    is_fast = meta.speed()[0] == "fast" and limits.left_this_hour(user.id) != 0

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
