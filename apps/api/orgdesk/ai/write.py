# SPDX-License-Identifier: AGPL-3.0-only

"""Help with a text a person is writing. Neither the text nor the answer is stored or logged."""

import asyncio
from contextlib import aclosing

from asgiref.sync import sync_to_async

from orgdesk.ai import budget, client, config, limits, prompts, sse
from orgdesk.ai.clean import Cleaner
from orgdesk.core import i18n
from orgdesk.core.errors import Conflict

ASK_AGAIN_SECONDS = 2


def run(user, action, text, instruction="", target_language=None):
    """The events of the answer, for `sse.response`. What cannot be answered is refused here with an OdError."""
    settings = config.get()
    if not settings["enabled"]:
        raise Conflict("ai_off", message_key="ai.ai_off")
    task, text = prompts.build(action, text, instruction, target_language)
    max_tokens = budget.answer_tokens(task, text, settings["context_tokens"])
    return _events(user, task, text, max_tokens, settings["parallel"])


async def _events(user, task, text, max_tokens, parallel):
    waiting = True
    try:
        while place := await _limits(limits.acquire, user.id, parallel):
            yield sse.event("waiting", {"position": place})
            await asyncio.sleep(ASK_AGAIN_SECONDS)
        waiting = False
    finally:
        if waiting:
            await asyncio.shield(_limits(limits.leave, user.id))

    cleaner, error = Cleaner(f"{task}\n{text}"), None
    messages = [{"role": "system", "content": task}, {"role": "user", "content": text}]
    async with limits.held(user.id), aclosing(client.stream(messages, max_tokens=max_tokens)) as answer:
        try:
            async for piece in answer:
                if clean := cleaner.feed(piece):
                    yield sse.event("delta", {"text": clean})
        except client.AiError as failed:
            error = failed.code
    if clean := cleaner.rest():
        yield sse.event("delta", {"text": clean})
    if error:
        message = i18n.t(f"ai.{error}", await sync_to_async(i18n.locale_of)(user))
        yield sse.event("error", {"code": error, "message": message})
    else:
        yield sse.event("done", {})


def _limits(function, *args):
    return sync_to_async(function, thread_sensitive=False)(*args)
