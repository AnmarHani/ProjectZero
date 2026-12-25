# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Translate a question into a list filter. Only the person's browser asks the list for results."""

import json
from contextlib import aclosing
from datetime import timedelta
from urllib.parse import urlencode

from asgiref.sync import sync_to_async

from projectzero.ai import budget, config, dates, names, prompts, states
from projectzero.ai.assistant import ask, router, sight, sources
from projectzero.ai.spelling import same_spelling, stands_in
from projectzero.core.errors import Invalid
from projectzero.org.workspace import the_workspace

BUILTINS = {
    "state group": ("state_group", "state", []),
    "priority": ("priority", "priority", []),
    "assignee": ("assignee_id", "person", []),
    "created by": ("created_by_id", "person", []),
    "label": ("label_id", "labels", []),
    "start date": ("start_date", "date", []),
    "due date": ("target_date", "date", []),
    "created": ("created_at", "date", []),
    "updated": ("updated_at", "date", []),
}
PRIORITIES = dict(
    zip(
        map(same_spelling, ("عاجلة", "عالية", "متوسطة", "منخفضة", "بلا أولوية")),
        (*prompts.PRIORITIES, "none"),
        strict=True,
    )
)
RELATIVE = {
    same_spelling(word): token
    for token, words in {
        "today": ("today", "اليوم"),
        "yesterday": ("yesterday", "أمس"),
        "tomorrow": ("tomorrow", "غدًا"),
        "this:m": ("this month", "هذا الشهر", "الشهر الحالي"),
        "this:q": ("this quarter", "هذا الربع"),
        "this:y": ("this year", "هذا العام"),
    }.items()
    for word in words
}
MINE = {"assignee_id__in": "@me"}
NUMBER_OPS = {"is": "exact", "greater than": "gt", "less than": "lt", "at least": "gte", "at most": "lte"}


def _invalid():
    return Invalid("not_a_filter", message_key="ai.not_a_filter")


def _properties(fields, room):
    """Never match a name omitted from the prompt or one that names more than one field."""
    labels_by_key = {}
    for labels, definition in fields:
        for label in filter(None, labels):
            key = same_spelling(label)
            if not key or key in BUILTINS:
                continue
            previous = labels_by_key.setdefault(key, (label, definition))
            if previous and previous[1] != definition:
                labels_by_key[key] = None
    properties = BUILTINS.copy()
    for label, definition in filter(None, labels_by_key.values()):
        cost = budget.estimate(label) + 4
        if cost <= room:
            properties[label] = definition
            room -= cost
    return properties


def _date(key, op, word, today):
    if key == "target_date" and op == "is" and word in ("overdue", "متاخر", "متاخره"):
        return {"and": [{"target_date__relative": "before_today"}, {"not": {"state_group__in": "completed,cancelled"}}]}
    relative = RELATIVE.get(word)
    if relative and op == "is":
        return {f"{key}__relative": relative}
    if relative == "today" and op in ("before", "after"):
        return {f"{key}__relative": f"{op}_today"}
    day = dates.read(word, today)
    if day is None:
        return None
    if op == "is":
        return {f"{key}__exact": day.isoformat()}
    if op in ("before", "after") and 1900 < day.year < 2999:
        if op == "before":
            return {f"{key}__range": f"1900-01-01,{day - timedelta(days=1)}"}
        return {f"{key}__range": f"{day + timedelta(days=1)},2999-12-31"}


def _condition(definition, op, value, place, today, question, user_id):
    key, kind, options = definition
    word = same_spelling(value)
    if kind in ("date", "datetime"):
        return _date(key, op, word, today)
    if kind in ("number", "money", "rating", "progress") and op in NUMBER_OPS:
        return {f"{key}__{NUMBER_OPS[op]}": word}
    if kind in ("text", "long_text", "link") and op in ("is", "contains"):
        lookup = "icontains" if op == "contains" or kind == "long_text" else "exact"
        return {f"{key}__{lookup}": value}
    if op != "is":
        return None
    if kind == "priority":
        priority = PRIORITIES.get(word, word)
        if priority in (*prompts.PRIORITIES, "none"):
            return {"priority__in": priority}
    if kind == "state":
        if group := states.group(word):
            return {"state_group__in": str(group)}
        if place and (state := states.match(word, place.states)[0]):
            return {"state_id__in": str(state["id"])}
    if kind == "checkbox" and word in ("yes", "true", "نعم", "no", "false", "لا"):
        return {f"{key}__exact": word in ("yes", "true", "نعم")}
    if kind == "person":
        if word in ("me", "myself", "انا", "لي", "الي"):
            return {f"{key}__in": "@me"}
        if word in ("my team", "فريقي"):
            if not place or not user_id:
                raise _invalid()
            teammates = sorted(set(map(str, sight.project_teammates(user_id, place))))
            if not teammates:
                raise _invalid()
            return {f"{key}__in": ",".join(teammates)}
        if word in ("my department", "قسمي"):
            return {f"{key}__in": "@my_department"}
        options = place.members if place else []
    if key == "label_id" and place:
        options = place.labels
    if options and stands_in(word, question):
        found, error = names.match(value, options)
        if found and not error:
            return {f"{key}__in": str(found)}


def read(answer, properties, place, today, question, user_id=None):
    try:
        parsed = json.loads(answer)
    except (ValueError, RecursionError):
        raise _invalid() from None
    if not isinstance(parsed, dict) or parsed.get("join") not in ("and", "or"):
        raise _invalid()
    rows = parsed.get("conditions")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 12:
        raise _invalid()
    sent = {same_spelling(label): definition for label, definition in properties.items()}
    good, unread = [], []
    for row in rows:
        if not isinstance(row, dict):
            raise _invalid()
        parts = [row.get(key) for key in ("property", "op", "value")]
        if not all(isinstance(part, str) and 1 <= len(part.strip()) <= 255 and part.isprintable() for part in parts):
            raise _invalid()
        label, op, value = (part.strip() for part in parts)
        definition = sent.get(same_spelling(label))
        if not definition:
            unread.append(label)
            continue
        op = same_spelling(op)
        # The condition editor has no negative date operator. Showing a positive one would invert the question.
        if op == "is not" and definition[1] in ("date", "datetime"):
            unread.append(value)
            continue
        condition = _condition(definition, "is" if op == "is not" else op, value, place, today, question, user_id)
        if condition:
            good.append({"not": condition} if op == "is not" else condition)
        else:
            unread.append(value)
    if not good:
        raise _invalid()
    tree = good[0] if len(good) == 1 else {parsed["join"]: good}
    if not place and tree != MINE and MINE not in tree.get("and", []):
        tree = {"and": [MINE, tree]}
    return tree, unread


def _prepare(user, project_id, sentence):
    place = sight.project(user, project_id) if project_id else None
    if project_id and not place:
        raise _invalid()
    room = config.for_capability("chat")["context_tokens"]
    properties = _properties(sight.filter_fields(user, place), room // 4)
    messages = prompts.filter_question(sentence, list(properties))
    tokens = room - sum(budget.estimate(m["content"]) for m in messages)
    if tokens < 100:
        raise _invalid()
    return place, properties, messages, min(tokens, 800)


def _result(user, place, sentence, properties, answer):
    tree, unread = read(answer, properties, place, dates.today(), sentence, user.id)
    try:
        valid = sight.check_filter(user, place, tree)
    except (Invalid, OverflowError):
        raise _invalid() from None
    if not valid:
        raise _invalid()
    address = None
    if place:
        query = urlencode({"pz_filter": json.dumps(tree, separators=(",", ":"))})
        address = f"/{the_workspace().slug}/projects/{place.id}/issues/?{query}"
    return {"tree": tree, "unread": unread, "open": address}


async def find(request, body, emit):
    user, sentence = request.user, sources.sentence(body)
    place, properties, messages, tokens = await sync_to_async(_prepare)(user, body["where"]["project"], sentence)
    answer = ""
    async with aclosing(ask.model(user, emit, messages, max_tokens=tokens, schema=prompts.filter_schema())) as pieces:
        async for waiting, piece in pieces:
            if waiting:
                yield waiting
            answer += piece
            if len(answer) > 16_384:
                raise _invalid()
    yield emit("filter", await sync_to_async(_result)(user, place, sentence, properties, answer))


ask.register_kind(router.FIND, find)
