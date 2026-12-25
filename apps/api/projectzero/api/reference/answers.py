# SPDX-License-Identifier: AGPL-3.0-only

"""What an answer holds, from what the tests have seen inside, changed the way `org/tokens/outside.py` changes it.

A test has only a few rows, so a field can be empty in all of them. What it holds is then taken from the same object in
other answers, from fields with the same name, or else from the end of its name."""

import re
from collections import defaultdict
from functools import cache

from projectzero.api.reference import learned
from projectzero.api.reference.shapes import merge, types
from projectzero.org.tokens.outside import _PAGING, FREE, hidden_among

# Pages with a number are given a cursor instead.
_NUMBERED = ("next_page", "total")
_ENVELOPE = {
    "next_cursor": {"type": ["string", "null"]},
    "total_count": {"type": ["integer", "null"]},
}


def of(key, seen):
    """[{"status", "type", "schema"}] for the address with this key, and whether the answer is a list in pages."""
    found, listed = [], False
    for status, answer in seen["answers"].items():
        schema = answer.get("schema")
        if schema:
            schema, listed = _shown(_complete(_for_programs(schema), _here(key)))
        for kind in learned.types_of(answer) or [None]:
            found.append({"status": int(status), "type": kind, "schema": schema if kind == learned.JSON else None})
    return found, listed


def _here(key):
    # Work items and docs know the day when they were archived, everything else the moment.
    archived = {"archived_at": _DAY} if _BY_DAY.search(key) else {}
    return archived | HERE.get(key, {})


def _for_programs(schema):
    schema = dict(schema)
    if "items" in schema:
        schema["items"] = _for_programs(schema["items"])
    if "additionalProperties" in schema:
        schema["additionalProperties"] = _for_programs(schema["additionalProperties"])
    if "properties" in schema:
        left_out = hidden_among(schema["properties"])
        schema["properties"] = {
            name: {"type": one["type"]} if name in FREE and "object" in types(one) else _for_programs(one)
            for name, one in schema["properties"].items()
            if name not in left_out
        }
        schema["required"] = [name for name in schema["required"] if name in schema["properties"]]
    return schema


def _shown(schema):
    if types(schema) == ["array"]:
        return _page({"results": schema}, []), True
    inner = schema.get("properties", {})
    if "array" not in types(inner.get("results", {})):
        if "array" not in types(schema):
            return schema, False
        # A list or an object, by what is asked for. No field is there each time.
        return _page(inner | {"results": {"type": "array", "items": schema["items"]}}, []) | {"required": []}, True
    hidden = _PAGING if "next_page_results" in inner else {*_ENVELOPE, *(_NUMBERED if "next_page" in inner else ())}
    rest = {name: one for name, one in inner.items() if name not in hidden}
    # In groups it would be an object, which no program is given.
    rest["results"] = {"type": "array", "items": merge(schema.get("items"), rest["results"].get("items"))}
    # An address that also gives a bare list has the other fields only when they are asked for.
    always = [] if "array" in types(schema) else [name for name in schema["required"] if name in rest]
    return _page(rest, always), True


def _page(properties, required):
    return {
        "type": "object",
        "properties": properties | _ENVELOPE,
        "required": sorted({*required, "results", *_ENVELOPE}),
    }


_ENDS = {
    "_at": {"type": "string", "format": "date-time"},
    "_date": {"type": "string", "format": "date"},
    "_on": {"type": "string", "format": "date"},
    "_id": {"type": "string", "format": "uuid"},
    "_url": {"type": "string"},
}
_NULL = {"type": "null"}
_UUID, _TEXT, _NUMBER = {"type": "string", "format": "uuid"}, {"type": "string"}, {"type": "integer"}
_MOMENT, _DAY = {"type": "string", "format": "date-time"}, {"type": "string", "format": "date"}
_BY_DAY = re.compile("work-items|docs|drafts|intake")


def _with(**fields):
    return {"type": "object", "properties": fields, "required": sorted(fields)}


_NAMES = _with(en=_TEXT, ar=_TEXT, label=_TEXT)
# What a field holds that was empty in every test, or that its name tells wrongly because it is used for two things.
_MEANT = {
    **dict.fromkeys(("parent", "estimate_point", "estimate", "default_assignee", "default_state", "lead"), _UUID),
    **dict.fromkeys(("project_lead", "duplicate_to", "cover_image_asset", "project", "asset", "work_item"), _UUID),
    **dict.fromkeys(("old_identifier", "avatar_asset"), _UUID),
    **dict.fromkeys(("external_id", "external_source", "cover_image", "emoji", "anchor", "comment"), _TEXT),
    **dict.fromkeys(("mobile_number", "organization_size", "label_name", "message_stripped", "cascade"), _TEXT),
    **dict.fromkeys(("role", "suggested_color", "amount"), _TEXT),
    **dict.fromkeys(("late_minutes", "minutes", "after_done_days", "next"), _NUMBER),
    **dict.fromkeys(("snoozed_till", "last_seen", "last_login_time", "archived_at"), _MOMENT),
    **dict.fromkeys(("start_date", "target_date"), _DAY),
    "error": _with(code=_TEXT, message=_TEXT),
    **dict.fromkeys(("skip_reason", "last_restore_test"), {"type": "object"}),
    "cancelled": _with(at=_MOMENT, by=_TEXT, reason=_TEXT),
    "item": _with(id=_UUID, ref=_TEXT),
    "places": {"type": "array", "items": {**_with(project=_UUID, department=_UUID), "required": []}},
}
# The areas of a token: a test sees only those that its own token has.
_AREAS = {"type": "object", "additionalProperties": {"type": "string", "enum": ["read", "write"]}}
_ACCESS = _with(
    role=_with(key=_TEXT, name=_TEXT),
    source=_with(kind=_TEXT, place=_TEXT),
    who=_with(id=_UUID, kind=_TEXT, label=_TEXT, people=_NUMBER),
)
# The same for the rows of a list.
_ROWS = {
    "audience": _with(kind=_TEXT, id=_UUID, label=_TEXT),
    "can": _TEXT,
    "folders": _with(id=_UUID, name=_NAMES),
    **dict.fromkeys(("gain", "lose"), _ACCESS),
    "home_shortcuts": _with(title_en=_TEXT, title_ar=_TEXT, url=_TEXT),
    "ignored": _TEXT,
    "issue_ids": _UUID,
    "kept": _with(id=_UUID, name=_TEXT, ref=_TEXT),
    "my_departments": _UUID,
    "named_people": _with(id=_UUID, display_name=_TEXT),
    "shared_with": _with(id=_UUID, name=_TEXT),
    "without_owner": _with(id=_UUID, name=_TEXT, updated_at=_MOMENT),
}
_LABELLED = _with(id=_UUID, label=_TEXT)
_PERSON = _with(
    **dict.fromkeys(("first_name", "last_name", "avatar", "avatar_url", "display_name"), _TEXT),
    id=_UUID,
    is_bot={"type": "boolean"},
)
# What a name means at some addresses only.
HERE = {
    "GET workload/places": {"departments": {"type": "array", "items": _LABELLED}},
    **dict.fromkeys(("GET dashboards", "POST dashboards"), {"project": _LABELLED}),
    **dict.fromkeys(("GET dashboards/{dashboard_id}", "PATCH dashboards/{dashboard_id}"), {"project": _LABELLED}),
    **dict.fromkeys(
        ("GET work-items/{work_item_id}/team", "PUT work-items/{work_item_id}/team"),
        {"assignees": {"type": "array", "items": _PERSON}},
    ),
    **dict.fromkeys(
        ("POST templates/{template_id}/preview", "POST template-schedules/preview"),
        {"estimate": _with(id={"type": ["string", "null"], "format": "uuid"}, value=_TEXT)},
    ),
    **{
        f"{method} projects/{{project_id}}/work-items/{{work_item_id}}/attachments": {"comment": _UUID}
        for method in ("GET", "POST")
    },
}
# From this share of the places on where a field was empty, it may be empty in the others too.
_OFTEN = 0.25
_ENOUGH = 6


def _complete(schema, here, inside=frozenset()):
    """`here` is what names mean at this address. `inside` has the objects around it, because one can hold others of
    its own kind."""
    names = frozenset(schema.get("properties", ()))
    twin = names not in inside and _twins().get(names)
    # Merged, not taken over: what this object does not always have is not promised because others have it.
    schema = {**merge(schema, twin), "type": schema["type"]} if twin else dict(schema)
    inside = inside | {names} if names else inside
    for key in ("items", "additionalProperties"):
        if schema.get(key):
            schema[key] = _complete(schema[key], here, inside)
    if names:
        schema["properties"] = {
            name: _field(name, _complete(one, here, inside), here) for name, one in schema["properties"].items()
        }
    return schema


def _field(name, one, here):
    elsewhere, is_often_empty = _fields().get(name, (None, False))
    kinds = set(types(one)) - {"null"}
    if name == "areas" and kinds == {"object"}:
        return _AREAS
    if not kinds:
        end = next((shape for end, shape in _ENDS.items() if name.endswith(end)), None)
        known = here.get(name) or _MEANT.get(name) or elsewhere or end
        return merge(known, _NULL) if known else {}
    if kinds == {"array"} and not one.get("items"):
        known = here.get(name) or (elsewhere and "array" in types(elsewhere) and elsewhere)
        return merge(one, known or {**one, "items": _ROWS.get(name, {})})
    if not elsewhere or kinds != set(types(elsewhere)) - {"null"}:
        return one
    # An object is what this address was seen to give, but a single value may be empty here as well.
    is_single = not kinds & {"array", "object"}
    return merge(one, _NULL) if is_single and is_often_empty else one


@cache
def _fields():
    """{name: (what the fields with this name hold, whether they are often empty)}, for the names that mean one thing
    in all answers."""
    found = defaultdict(list)
    for schema in _all():
        for name, one in _named(schema):
            found[name].append(one)
    return {
        name: (together, sum("null" in types(one) for one in some) >= _OFTEN * len(some))
        for name, some in found.items()
        if (together := _together(some))
    }


@cache
def _twins():
    """{names of the fields: the object}. With as many names in common it is the same object, from the same code.
    Only pages look the same around quite different rows."""
    found = {}
    for schema in _all():
        for one in _objects(schema):
            names = frozenset(one["properties"])
            if len(names) >= _ENOUGH and "results" not in names:
                found[names] = merge(found.get(names), one)
    return found


@cache
def _all():
    answers = [answer for seen in learned.everything().values() for answer in seen["answers"].values()]
    return [_for_programs(answer["schema"]) for answer in answers if answer.get("schema")]


def _objects(schema):
    if schema.get("properties"):
        yield schema
    for one in [*schema.get("properties", {}).values(), schema.get("items"), schema.get("additionalProperties")]:
        if one:
            yield from _objects(one)


def _named(schema):
    for name, one in schema.get("properties", {}).items():
        yield name, one
        yield from _named(one)
    for key in ("items", "additionalProperties"):
        if schema.get(key):
            yield from _named(schema[key])


def _together(some):
    """One description for all of them, or None when they are not the same thing."""
    kinds = {frozenset(types(one)) - {"null"} for one in some} - {frozenset()}
    if len(kinds) != 1:
        return None
    full = [one for one in some if types(one) != ["null"]]
    if "array" in types(full[0]):
        items = [one["items"] for one in full if one.get("items")]
        if not items or not (inner := _together(items)):
            return None
        return {"type": "array", "items": inner}
    if "object" in types(full[0]) and len({frozenset(one.get("properties", {})) for one in full}) > 1:
        return None
    together = None
    for one in some:
        together = merge(together, one)
    return together
