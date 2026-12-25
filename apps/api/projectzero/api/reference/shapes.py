# SPDX-License-Identifier: AGPL-3.0-only

"""Descriptions of JSON, learned from examples: `of` one value, `merge` two of them, and `unknown` for what a
description does not have. They are JSON Schema, so they go into the reference as they are."""

import re

# Keys that are no names of fields: IDs, numbers, days, and the steps of an automation, such as "n1".
_KEY = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}|n?\d+|\d{4}-\d\d(-\d\d)?|None|null", re.I)
_FORMATS = {
    "uuid": re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I),
    "date-time": re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)?"),
    "date": re.compile(r"\d{4}-\d\d-\d\d"),
}
# What people or other programs put together, and what depends on a kind. It is described in words.
FREE = {"type": "object"}


def of(value, free=frozenset()):
    """The description of one value. The keys in `free` hold objects of any form."""
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "boolean"}
    if isinstance(value, int):
        return {"type": "integer"}
    if isinstance(value, float):
        return {"type": "number"}
    if isinstance(value, str):
        found = next((name for name, pattern in _FORMATS.items() if pattern.fullmatch(value)), None)
        return {"type": "string", "format": found} if found else {"type": "string"}
    if isinstance(value, list):
        items = None
        for one in value:
            items = merge(items, of(one, free))
        return {"type": "array", "items": items or {}}
    if value and all(_KEY.fullmatch(key) for key in value):
        inner = None
        for one in value.values():
            inner = merge(inner, of(one, free))
        return {"type": "object", "additionalProperties": inner}
    known = {key: dict(FREE) if key in free and isinstance(one, dict) else of(one, free) for key, one in value.items()}
    return {"type": "object", "properties": known, "required": sorted(known)}


def types(shape):
    kinds = shape.get("type", [])
    return [kinds] if isinstance(kinds, str) else kinds


def merge(one, other):
    """The description that both fit."""
    if not one or not other:
        return one or other or {}
    if one == other:
        return one
    kinds = sorted({*types(one), *types(other)} - ({"integer"} if "number" in types(one) + types(other) else set()))
    merged = {"type": kinds[0] if len(kinds) == 1 else kinds}
    with_text = [shape for shape in (one, other) if "string" in types(shape)]
    formats = {shape.get("format") for shape in with_text}
    if len(formats) == 1 and None not in formats:
        merged["format"] = formats.pop()
    if any("items" in shape for shape in (one, other)):
        merged["items"] = merge(one.get("items"), other.get("items"))
    return merged | _merged_object(one, other)


def _merged_object(one, other):
    [*objects] = [shape for shape in (one, other) if "object" in types(shape)]
    if len(objects) < 2:
        return {key: shape[key] for shape in objects for key in _OF_OBJECTS if key in shape}
    if any(not shape.keys() & set(_OF_OBJECTS) for shape in objects):
        return {}  # Free, once and for all.
    empty = [shape for shape in objects if shape.get("properties") == {}]
    if empty:
        # An empty object says nothing about the keys that are otherwise there, only that none has to be.
        [rest] = [shape for shape in objects if shape is not empty[0]]
        kept = {key: rest[key] for key in _OF_OBJECTS if key in rest}
        return kept | ({"required": []} if "properties" in rest else {})
    if any("additionalProperties" in shape for shape in objects):
        inner = None
        for shape in objects:
            for value in [shape.get("additionalProperties"), *shape.get("properties", {}).values()]:
                inner = merge(inner, value)
        return {"additionalProperties": inner}
    first, second = (shape["properties"] for shape in objects)
    return {
        # In this order, not in that of a set, which is another one in each process.
        "properties": {key: merge(first.get(key), second.get(key)) for key in first | second},
        "required": sorted(set(one["required"]) & set(other["required"])),
    }


_OF_OBJECTS = ("properties", "required", "additionalProperties")


def unknown(shape, value, at=""):
    """Where the value has something that its description does not know, or lacks what is promised."""
    if not shape:
        return
    kind = "object" if isinstance(value, dict) else "array" if isinstance(value, list) else of(value)["type"]
    allowed = types(shape)
    if kind not in allowed and not (kind == "integer" and "number" in allowed):
        yield f"{at or 'answer'}: {kind}"
    elif isinstance(value, list):
        for one in value:
            yield from unknown(shape.get("items"), one, f"{at}[]")
    elif isinstance(value, dict) and "properties" in shape:
        for key in shape["required"]:
            if key not in value:
                yield f"{at}.{key}: not there"
        for key, one in value.items():
            if key in shape["properties"]:
                yield from unknown(shape["properties"][key], one, f"{at}.{key}")
            else:
                yield f"{at}.{key}: not described"
    elif isinstance(value, dict) and "additionalProperties" in shape:
        for one in value.values():
            yield from unknown(shape["additionalProperties"], one, f"{at}.*")
