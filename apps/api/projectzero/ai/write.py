# SPDX-License-Identifier: AGPL-3.0-only

"""Help with a text a person is writing. Neither the text nor the answer is stored or logged."""

from contextlib import aclosing

from asgiref.sync import sync_to_async

from projectzero.ai import budget, client, config, limits, prompts, sse
from projectzero.ai.clean import Cleaner
from projectzero.core import i18n
from projectzero.core.errors import Conflict


def run(user, action, text, instruction="", target_language=None):
    """The events of the answer, for `sse.response`. What cannot be answered is refused here with an PzError."""
    settings = config.for_capability("text")
    if not settings["enabled"]:
        raise Conflict("ai_off", message_key="ai.ai_off")
    task, text = prompts.build(action, text, instruction, target_language)
    max_tokens = budget.answer_tokens(task, text, settings["context_tokens"])
    limits.check_hourly(user.id)
    return _events(user, task, text, max_tokens, settings)


async def _events(user, task, text, max_tokens, settings):
    async with aclosing(limits.wait_for_place(user.id, settings["parallel"])) as line:
        async for place in line:
            yield sse.event("waiting", {"position": place})

    cleaner, error = Cleaner(f"{task}\n{text}"), None
    messages = prompts.with_extra_instructions(
        [{"role": "system", "content": task}, {"role": "user", "content": text}],
        "text",
        settings.get("extra_instructions", ""),
        prompts.language_of(text or instruction_of(task)),
    )
    async with (
        limits.held(user.id),
        aclosing(client.stream(messages, max_tokens=max_tokens, settings=settings)) as answer,
    ):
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


def instruction_of(task):
    return task
