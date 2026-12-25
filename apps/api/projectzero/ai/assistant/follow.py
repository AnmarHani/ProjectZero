# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A follow-up edits a still-open signed plan. No earlier sentence is kept or sent to the model."""

import json
from contextlib import aclosing
from uuid import UUID

from asgiref.sync import sync_to_async

from projectzero.ai import budget, client, dates, prompts
from projectzero.ai.assistant import ask, change, plan, reader, refs, seal, sight, sources
from projectzero.ai.assistant.meta import MAX_STEPS
from projectzero.ai.run_models import Run
from projectzero.core.errors import Invalid, NotFound

EDITABLE = {"item.create", "personal.create", "item.change", "personal.change"}


def read(user, tokens):
    """Verify ownership, origin and current visibility before opening the stream."""
    if not 1 <= len(tokens) <= MAX_STEPS:
        raise NotFound()
    ids, steps, keys = set(), {}, []
    for token in tokens:
        id, n, action = seal.read(user, token)
        if action["kind"] not in EDITABLE or n in steps:
            raise NotFound()
        ids.add(id)
        steps[n] = action
        if thing := action.get("thing"):
            keys.append((thing["kind"], thing["id"]))
    if len(ids) != 1 or Run.objects.filter(id=ids.pop()).exists():
        raise NotFound()
    targets = {(row.kind, str(row.id)): row for row in refs.reread(user, keys)}
    if len(targets) != len(set(keys)):
        raise NotFound()
    projects = {
        UUID(project_id)
        for step in steps.values()
        if (project_id := step["fields"].get("project_id") or (step.get("thing") or {}).get("project_id"))
    }
    places = {id: sight.project(user, id) for id in projects}
    if not all(places.values()):
        raise NotFound()
    return dict(sorted(steps.items())), places, targets


def _place(step, places):
    key = step["fields"].get("project_id") or (step.get("thing") or {}).get("project_id")
    return places.get(UUID(key)) if key else None


def _lines(steps, places, room):
    lines = []
    for n, step in steps.items():
        fields = step["fields"]
        title = fields.get("title") or (step.get("thing") or {}).get("title", "")
        status = "done" if fields.get("done") else ""
        if place := _place(step, places):
            status = next((s["group"] for s in place.states if str(s["id"]) == fields.get("state_id")), "")
        value = " | ".join(
            filter(
                None,
                [
                    " ".join(title.split())[:120],
                    status,
                    fields.get("priority"),
                    fields.get("target_date") or fields.get("due_on"),
                ],
            )
        )
        room -= budget.estimate(value) + 10
        if room < 0 or len(lines) >= sources.MAX_LINES:
            break
        lines.append(sources.Line(n, step["kind"], None, value, value))
    return lines


def _parse(text):
    try:
        changes = json.loads(text.strip().removeprefix("```json").removesuffix("```"))
    except (ValueError, RecursionError):
        raise client.AiError("ai_unreadable") from None
    if not isinstance(changes, dict) or not all(
        isinstance(changes.get(key, []), list) for key in ("edit", "add", "drop")
    ):
        raise client.AiError("ai_unreadable")
    return changes


def _apply(user, sentence, tokens, lines, changes):
    # The model may have taken minutes. Verify visibility, expiry and whether the original ran in the meantime.
    steps, places, targets = read(user, tokens)
    allowed = sight.open_to_add(user) if places else {}
    shown = {line.n for line in lines}
    dropped = {n for n in changes.get("drop", []) if type(n) is int and n in shown}
    updated = False
    for edit in changes.get("edit", []):
        if not isinstance(edit, dict) or type(n := edit.get("s")) is not int or n not in shown or n in dropped:
            continue
        step = steps[n]
        proposal = reader.checked({**edit, "do": "change"})
        if not proposal:
            continue
        place = _place(step, places)
        thing = step.get("thing")
        target = targets[(thing["kind"], thing["id"])] if thing else None
        current = (target.values if target else {}) | step["fields"]
        found = change.edits(user, proposal, place, sentence, current)
        if not found.fields and not found.marks:
            continue
        updated = True
        if target:
            for key in found.fields.keys() | {mark["field"] for mark in found.marks}:
                if key in target.values:
                    step["before"].setdefault(key, target.values[key])
        step["fields"].update(found.fields)
        step["marks"] = [mark for mark in step["marks"] if mark["field"] not in found.fields] + found.marks
    kept, renumbered = [], {}
    for n, action in steps.items():
        if n in dropped or any(required not in renumbered for required in action["after"]):
            continue
        action["after"] = [renumbered[required] for required in action["after"]]
        if action["after"] and "parent" in action["fields"]:
            action["fields"]["parent"] = "s" + str(action["after"][0])
        if place := _place(action, places):
            action.update(change._rights(place.id in allowed))
        kept.append(action)
        renumbered[n] = len(kept)
    place = next(iter(places.values())) if len(places) == 1 else None
    for step in changes.get("add", []):
        proposal = reader.checked(step)
        if proposal and proposal["do"] == "create" and proposal.get("title"):
            action = plan.check(user, proposal, [], place, sentence)
            under = proposal.get("under")
            if isinstance(under, str):
                parent = renumbered.get(int(under[1:]))
                if parent is None:
                    continue
                under = f"s{parent}"
            if action and change.attach(action, under, kept):
                if place:
                    action.update(change._rights(place.id in allowed))
                kept.append(action)
                updated = True
    if not updated and not dropped:
        raise Invalid("cannot_do_this", message_key="ai.cannot_do_this")
    return kept


async def propose(user, body, emit, context_tokens, previous):
    steps, places, _ = previous
    sentence = sources.sentence(body)
    lines = _lines(steps, places, int(context_tokens * budget.LINES_SHARE))
    if not lines:
        raise Invalid("nothing_found", message_key="ai.nothing_found")
    if len(lines) < len(steps):
        yield emit("note", {"code": "lines_cut", "used": len(lines), "of": len(steps)}), None
    today = await sync_to_async(dates.today)(user)
    messages = prompts.follow(sentence, lines, today)
    answer = ask.model(
        user, emit, messages, max_tokens=budget.plan_tokens(context_tokens), schema=prompts.follow_schema(lines)
    )
    pieces = []
    async with aclosing(answer):
        async for event, piece in answer:
            if event:
                yield event, None
            else:
                pieces.append(piece)
    changes = _parse("".join(pieces))
    yield None, await sync_to_async(_apply)(user, sentence, body["plan"], lines, changes)
