# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Turn proposed edits into actions on numbered rows that code, never the model, selected."""

from contextlib import aclosing

from asgiref.sync import sync_to_async

from projectzero.ai import budget, dates, names, prompts, states
from projectzero.ai.assistant import actions, ask, plan, reader, refs, sight, sources
from projectzero.ai.clean import Cleaner
from projectzero.ai.spelling import same_spelling, stands_in
from projectzero.core.errors import Invalid
from projectzero.org.workspace import the_workspace


def _thing(user, target):
    slug = the_workspace().slug
    return {
        "kind": target.kind,
        "id": str(target.id),
        "project_id": str(target.project_id) if target.project_id else None,
        "title": target.title,
        "ref": target.ref,
        "link": f"/{slug}/browse/{target.ref}/" if target.ref else f"/{slug}/profile/{user.id}/personal-tasks",
    }


def _rights(allowed):
    return {"checked": allowed, "can_run": allowed, "why_not": None if allowed else "no_right"}


def comment(user, target, text, *, allowed=None):
    if target.kind != "item":
        return None
    clean = Cleaner("")
    body = (clean.feed(text) + clean.rest()).strip()
    if not body:
        return None
    if allowed is None:
        allowed = sight.can_add(user, target.project_id)
    return actions.make(
        "item.comment",
        {"item_id": str(target.id), "text": body[:2000]},
        thing=_thing(user, target),
        **_rights(allowed),
        marks=[{"field": "text", "code": "cut", "word": ""}] if len(body) > 2000 else [],
    )


def _members(found, field, words, choices, current, own, user):
    """An explicit + or - edits the set. Unrecognized names never remove existing entries."""
    if not words:
        return
    ids = set(current) if any(word.startswith(("+", "-")) for word in words) else set()
    matched = False
    for raw in words:
        word = raw.lstrip("+-").strip()
        if not word:
            continue
        if not stands_in(word.rstrip("?؟ "), own):
            key, code = None, "not_your_words"
        elif field == "assignee_ids" and same_spelling(word) in plan.ME:
            key = user.id if any(entry["id"] == user.id for entry in choices) else None
            code = None if key else "nobody_found"
        else:
            key, code = names.match(word, choices)
        if key:
            matched = True
            if raw.startswith("-"):
                ids.discard(str(key))
            else:
                ids.add(str(key))
        found.put(field, None, code, word)
    if matched:
        found.put(field, sorted(ids))


def edits(user, step, place, own, current):
    """Shared with follow-ups. Never use another person's title as the source of a name."""
    found = plan._Found()
    if title := step.get("title"):
        plan._put_title(found, title, None, own)
    if (priority := step.get("priority", "").lower()) in (*prompts.PRIORITIES, "none"):
        found.put("priority", priority)
    for word, name in [(step.get("due"), "target_date" if place else "due_on"), (step.get("start"), "start_date")]:
        if not word or (not place and name == "start_date"):
            continue
        day = dates.read(word, dates.today(user))
        found.put(name, day and day.isoformat(), None if day else "not_a_date", word)
    if status := step.get("status"):
        if place:
            plan._put_status(found, status, place)
        elif states.group(status) == "unstarted":
            found.put("done", False)
        else:
            plan._put_status(found, status, None)
    if not place:
        return found
    if who := step.get("who"):
        _members(found, "assignee_ids", [who], place.members, current.get("assignee_ids", []), own, user)
    _members(found, "label_ids", step.get("labels", []), place.labels, current.get("label_ids", []), own, user)
    for key in ("cycle", "module"):
        if word := step.get(key):
            field = "cycle_id" if key == "cycle" else "module_ids"
            id, code = sight.named_placement(user, place.id, key, word)
            found.put(field, (str(id) if key == "cycle" else [str(id)]) if id else None, code, word)
    return found


def attach(action, parent, prior):
    """A model may point only to a preceding item creation in the same project."""
    if parent is None:
        return True
    if action["kind"] != "item.create" or not isinstance(parent, str):
        return False
    n = int(parent[1:])
    if n > len(prior) or prior[n - 1]["kind"] != "item.create":
        return False
    if prior[n - 1]["fields"]["project_id"] != action["fields"]["project_id"]:
        return False
    action["fields"]["parent"] = parent
    action["after"] = [n]
    return True


def _change(user, target, place, step, sentence, targets, allowed):
    found = edits(user, step, place, sentence, target.values)
    if place and type(step.get("under")) is int and 1 <= step["under"] <= len(targets):
        parent = targets[step["under"] - 1]
        if parent.project_id == target.project_id and parent.id != target.id:
            found.put("parent", str(parent.id))
    values = {k: v for k, v in found.fields.items() if v != target.values.get(k)}
    if not values:
        return None
    before = {
        k: target.values[k] for k in values.keys() | {mark["field"] for mark in found.marks} if k in target.values
    }
    name = "item_id" if place else "task_id"
    return actions.make(
        target.kind + ".change",
        {name: str(target.id), **values},
        thing=_thing(user, target),
        before=before,
        marks=found.marks,
        **_rights(allowed),
    )


def _move(user, task, place):
    return actions.make(
        "personal.move",
        {"task_id": str(task.id), "project_id": str(place.id)},
        thing=_thing(user, task),
        before={"done": False},
        revision=task.revision,
        readers={"project_id": str(place.id), "members": place.members_count},
    )


def _prepare(user, body):
    sentence, where = sources.sentence(body), body["where"]
    targets = refs.find(user, sentence, where, body.get("lines", []))
    if not targets:
        raise Invalid("nothing_found", message_key="ai.nothing_found")
    line = same_spelling(sentence)
    places = {id: sight.project(user, id) for id in {t.project_id for t in targets if t.project_id}}
    if any(not place for place in places.values()):
        raise Invalid("nothing_found", message_key="ai.nothing_found")
    if project := refs.project_destination(line, places.values()):
        if places:
            raise Invalid("cannot_do_this", message_key="ai.cannot_project")
        # An explicit move to a different project must never fall back to the open one.
        current = {
            "this project",
            "the project",
            "current project",
            "the current project",
            "هذا المشروع",
            "المشروع الحالي",
            "المشروع",
        }
        page = where["project"] if project in current else None
        destination = sources.place(user, {"text": project, "where": {"project": page}})
        if not destination:
            raise Invalid("nothing_found", message_key="ai.nothing_found")
        return targets, {}, "", [_move(user, t, destination) for t in targets if not t.values["done"]]
    description = ""
    if refs.SPLIT.search(line):
        if len(targets) != 1 or not targets[0].project_id:
            raise Invalid("cannot_do_this", message_key="ai.cannot_do_this")
        item = sight.item(user, targets[0].id)
        if not item:
            raise Invalid("nothing_found", message_key="ai.nothing_found")
        description = item.description
    return targets, places, description, None


def _translate(user, sentence, targets, places, steps):
    line = same_spelling(sentence)
    allowed = sight.open_to_add(user)
    proposed = []
    for step in steps:
        if not step:
            continue
        if len(targets) > sources.MAX_LINES:
            if proposed:
                break
            if step["do"] != "change" or step.get("on") != "all":
                continue
        if step["do"] == "create" and refs.SPLIT.search(line) and len(targets) == 1:
            if step.get("under", 1) != 1:
                continue
            parent = targets[0]
            action = plan.check(user, step, [], places[parent.project_id], sentence)
            if action:
                action["fields"]["parent"] = str(parent.id)
                action.update(_rights(parent.project_id in allowed))
                proposed.append(action)
            continue
        if step["do"] not in ("change", "comment"):
            continue
        on = step.get("on")
        if on == "all":
            on = range(1, len(targets) + 1)
        elif len(targets) > sources.MAX_LINES or not isinstance(on, list):
            continue
        for n in dict.fromkeys(on):
            if not 1 <= n <= len(targets):
                continue
            target = targets[n - 1]
            can_run = not target.project_id or target.project_id in allowed
            if step["do"] == "comment":
                action = comment(user, target, step.get("text", ""), allowed=can_run)
            else:
                action = _change(user, target, places.get(target.project_id), step, sentence, targets, can_run)
            if action:
                proposed.append(action)
    return proposed


async def propose(user, body, emit, context_tokens):
    """Yield read/waiting events, then the reviewed actions. Never fall through to task creation."""
    targets, places, description, direct = await sync_to_async(_prepare)(user, body)
    lines = [target.line(i) for i, target in enumerate(targets, 1)]
    count = len(lines)
    room = int(context_tokens * budget.LINES_SHARE)
    if direct is None and count <= sources.MAX_LINES:
        for i, line in enumerate(lines):
            cost = budget.estimate(line.text) + 10
            if cost > room:
                lines, targets = lines[:i], targets[:i]
                yield emit("note", {"code": "lines_cut", "used": i, "of": count}), None
                break
            room -= cost
    if not lines:
        raise Invalid("text_too_long", message_key="ai.text_too_long")
    shown = [{"n": line.n, "kind": line.kind, "id": str(line.id), "text": line.text} for line in lines]
    yield (
        emit("read", {"what": "items" if places else "personal", "used": len(lines), "of": count, "lines": shown}),
        None,
    )
    if direct is not None:
        yield None, direct
        return
    sentence = sources.sentence(body)
    today = await sync_to_async(dates.today)(user)
    if count > sources.MAX_LINES:
        lines = []
    description = budget.cut(description, room)
    messages = prompts.change(sentence, lines, today, count=count, description=description)
    answer = ask.model(
        user, emit, messages, max_tokens=budget.plan_tokens(context_tokens), schema=prompts.change_schema(lines)
    )
    found = []
    async with aclosing(answer), aclosing(reader.steps(answer)) as steps:
        async for waiting, step in steps:
            if waiting:
                yield waiting, None
            elif step and len(found) < 50:
                found.append(step)
    yield None, await sync_to_async(_translate)(user, sentence, targets, places, found)
