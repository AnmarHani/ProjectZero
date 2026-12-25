# SPDX-License-Identifier: AGPL-3.0-only

"""Answers an instruction with a plan: actions that were checked and signed, each sent as soon as it is ready.

Nothing is changed here and nothing is stored.
"""

import uuid
from contextlib import aclosing

from asgiref.sync import sync_to_async
from django.utils import timezone

from projectzero.ai import budget, client, config, dates, prompts
from projectzero.ai.assistant import (
    approvals,
    ask,
    change,
    follow,
    intents,
    meta,
    plan,
    reader,
    refs,
    router,
    seal,
    sources,
)
from projectzero.ai.assistant import request as request_drafts
from projectzero.ai.assistant.meta import MAX_STEPS
from projectzero.core.errors import Conflict, Invalid


def do(request, body, emit):
    previous = follow.read(request.user, body["plan"]) if body.get("plan") else None
    return _propose(request, body, emit, previous)


async def _propose(request, body, emit, previous):
    settings = await sync_to_async(config.for_capability)("chat")
    if not settings["allow_agentic"]:
        raise Conflict("agentic_disabled", message_key="ai.agentic_disabled")
    user, sentence = request.user, sources.sentence(body)
    if approvals.matches(body["text"]):
        queue, proposed = await sync_to_async(approvals.review)(user, body["text"], MAX_STEPS)
        if queue is not None:
            yield emit("approvals", queue)
            return
        plan_id = uuid.uuid4()
        yield emit("plan", _head(plan_id, None) | {"target": {"kind": "approvals"}})
        for n, action in enumerate(proposed, 1):
            yield emit("step", {"n": n, "signed": seal.sign(user, plan_id, n, action), **action})
        return
    if reason := router.never(sentence):
        raise _cannot(reason, sentence)
    intent = intents.parse(sentence)
    new_request = intent and intent[0] == "request"
    if intent and not new_request:
        kind, _ = intent
        if kind != "title" or "\n" not in body["text"].strip():
            available = await sync_to_async(meta.available)(user)
            yield emit("clarify", {"reason": kind, "actions": available, "personal": sources.wants_personal(sentence)})
            return
    if new_request or request_drafts.matches(sentence):
        choices = await sync_to_async(request_drafts.choices_for)(user, sentence)
        if choices or new_request or request_drafts.explicit(sentence):
            async with aclosing(request_drafts.propose(request, body, emit, choices)) as stream:
                async for event in stream:
                    yield event
            return
    if previous or refs.names(sentence, body["where"], body.get("lines", [])):
        args = (user, body, emit, settings["context_tokens"])
        stream = follow.propose(*args, previous) if previous else change.propose(*args)
        async with aclosing(stream):
            async for event, proposed in stream:
                if event:
                    yield event
                    continue
                if not proposed:
                    raise _cannot("unclear", sentence)
                plan_id = uuid.uuid4()
                first = proposed[0]
                project = first["fields"].get("project_id") or (first.get("thing") or {}).get("project_id")
                head = _head(plan_id, None)
                if project:
                    head["target"] = {"kind": "project", "id": project}
                yield emit("plan", head)
                for n, action in enumerate(proposed[:MAX_STEPS], 1):
                    yield emit("step", {"n": n, "signed": seal.sign(user, plan_id, n, action), **action})
                if len(proposed) > MAX_STEPS:
                    yield emit("note", {"code": "left_out", "used": MAX_STEPS, "of": len(proposed)})
        return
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
    context_tokens = settings["context_tokens"]
    answer = ask.model(
        user,
        emit,
        prompts.plan(sentence, lines, today, kind="item.create" if place else "personal.create"),
        max_tokens=budget.plan_tokens(context_tokens),
        schema=prompts.plan_schema(lines, project=bool(place)),
    )
    prior = []
    plan_id, good, bad, reason, failed = uuid.uuid4(), 0, 0, None, None
    async with aclosing(answer), aclosing(reader.steps(answer)) as raw, aclosing(_by_line(raw, lines)) as steps:
        try:
            async for waiting, step in steps:
                if waiting:
                    yield waiting
                    continue
                if step and step["do"] == "nothing":
                    reason = reason or step.get("why", "unclear")
                    continue
                action = step and await sync_to_async(plan.check)(user, step, lines, place, sentence)
                if not action or not change.attach(action, step.get("under"), prior):
                    bad += 1
                    continue
                prior.append(action)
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


async def _by_line(steps, lines):
    """For a multiline sticky, match edits by source number. A model may merge, repeat or reorder entries."""
    sticky = [line for line in lines if line.kind == "sticky"]
    if len({line.id for line in sticky}) == len(sticky):
        async for event in steps:
            yield event
        return

    # Sticky lines come first. Stream them in order as soon as possible. A refusal, unreadable answer
    # or interrupted request must never be turned into a fresh plan by the fallback.
    pending, following, accepted = {}, 1, False
    async for waiting, step in steps:
        n = step and step.get("from")
        if not step or step["do"] != "create" or not n or not 1 <= n <= len(sticky):
            yield waiting, step
            continue
        if n < following or n in pending:
            yield None, None
            continue
        accepted = True
        pending[n] = step
        while following in pending:
            yield None, pending.pop(following)
            following += 1
    if accepted:
        for n in range(following, len(sticky) + 1):
            yield None, pending.get(n, {"do": "create", "from": n})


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
