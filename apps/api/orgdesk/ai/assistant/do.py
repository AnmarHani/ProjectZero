# SPDX-License-Identifier: AGPL-3.0-only

"""Answers an instruction with a plan: actions that were checked and signed, each sent as soon as it is ready.

Nothing is changed here and nothing is stored. `docs/design.md` 11.13 describes the events.
"""

import uuid
from contextlib import aclosing

from asgiref.sync import sync_to_async
from django.utils import timezone

from orgdesk.ai import budget, client, config, dates, prompts
from orgdesk.ai.assistant import ask, plan, reader, router, seal, sources
from orgdesk.ai.assistant.meta import MAX_STEPS
from orgdesk.core.errors import Invalid


async def do(request, body, emit):
    user, sentence = request.user, sources.sentence(body)
    if reason := router.never(sentence):
        raise _cannot(reason, sentence)
    lines, used, of = await sync_to_async(sources.lines)(user, body)
    place = await sync_to_async(sources.place)(user, body)
    for source in filter(of.get, of):
        shown = [line for line in lines if line.kind == sources.KINDS[source]]
        yield emit("read", {"what": source, "used": used[source], "of": of[source], "lines": list(map(_shown, shown))})
    if of and not lines:
        raise Invalid("nothing_found", message_key="ai.nothing_found")
    if not place and lines and {line.kind for line in lines} == {sources.KINDS["personal"]}:
        # They are personal tasks already, and no project is named.
        raise Invalid("cannot_do_this", message_key="ai.cannot_do_this")

    today = await sync_to_async(dates.today)(user)
    context_tokens = (await sync_to_async(config.get)())["context_tokens"]
    answer = ask.model(
        user,
        emit,
        prompts.plan(sentence, lines, today),
        max_tokens=budget.plan_tokens(context_tokens),
        schema=prompts.plan_schema(lines),
    )
    plan_id, good, bad, reason, failed = uuid.uuid4(), 0, 0, None, None
    async with aclosing(answer), aclosing(reader.steps(answer)) as steps:
        try:
            async for waiting, step in steps:
                if waiting:
                    yield waiting
                    continue
                if step and step["do"] == "nothing":
                    reason = reason or step.get("why", "unclear")
                    continue
                action = step and await sync_to_async(plan.check)(user, step, lines, place, sentence)
                if not action:
                    bad += 1
                    continue
                good += 1
                if good == 1:
                    yield emit("plan", _head(plan_id, place))
                if good <= MAX_STEPS:
                    yield emit("step", {"n": good, "signed": seal.sign(user, plan_id, good, action), **action})
        except client.AiError as error:
            # What was sent so far stays valid.
            failed = error
    if bad:
        yield emit("note", {"code": "dropped", "used": good, "of": good + bad})
    if good > MAX_STEPS:
        yield emit("note", {"code": "left_out", "used": MAX_STEPS, "of": good})
    if failed:
        raise failed
    if not good:
        raise _cannot(reason, sentence) if reason else client.AiError("ai_unreadable")


def _shown(line):
    return {"n": line.n, "kind": line.kind, "id": line.id and str(line.id), "text": line.text}


def _head(plan_id, place):
    target = {"kind": "project", "id": str(place.id)} if place else {"kind": "personal"}
    return {"id": str(plan_id), "expires_at": (timezone.now() + seal.LASTS).isoformat(), "target": target}


def _cannot(reason, sentence):
    """What the assistant does not do, in a fixed sentence that says where the person can."""
    if reason not in prompts.REASONS:
        reason = "unclear"
    if reason == "delete" and sources.names_stickies(sentence):
        reason = "delete_sticky"
    return Invalid("cannot_do_this", message_key=f"ai.cannot_{reason}")


ask.register_kind(router.DO, do)
