# SPDX-License-Identifier: AGPL-3.0-only

"""Checks what an agent sent against the schema of the tool, with a sentence for each thing that is wrong.

It knows the few words that the tools use: objects and lists of texts, numbers, days and choices."""

import json
from datetime import date

from projectzero.ai.spelling import DIGITS

_TYPES = {"string": str, "integer": int, "object": dict, "boolean": bool, "array": list, "null": type(None)}


def problems(schema, given):
    """Of the arguments of a tool, where null is the same as leaving out."""
    known = schema["properties"]
    for name in given:
        if name not in known:
            yield f"There is no parameter {name[:60]}. There are: {', '.join(known) or 'none'}."
    for name in schema.get("required", ()):
        if given.get(name) in (None, ""):
            yield f"{name} is missing."
    for name, value in given.items():
        if name in known and value is not None:
            yield from _problems_of(name, known[name], value)


def problems_of_fields(rules, fields):
    """Of `fields`, where null empties what can be empty. Names without a rule are not looked at."""
    for name, value in fields.items():
        if name in rules:
            if value is None and "null" not in _kinds(rules[name]):
                yield f"{name} cannot be empty. Leave it out to keep it as it is."
            elif value is not None:
                yield from _problems_of(name, rules[name], value)


def in_western_digits(rules, given):
    """Days and numbers as the server reads them: "٣٠" is 30."""
    return {name: _western(rules[name], value) if name in rules else value for name, value in given.items()}


def _western(rule, value):
    is_number = "integer" in _kinds(rule)
    if not isinstance(value, str) or not (is_number or rule.get("format") == "date"):
        return value
    text = value.strip().translate(DIGITS)
    return int(text) if is_number and text.isdecimal() and len(text) < 10 else text


def _kinds(rule):
    kinds = rule.get("type", ())
    return (kinds,) if isinstance(kinds, str) else kinds


def _problems_of(name, rule, value):
    kinds = _kinds(rule)
    if kinds and not any(_is(value, kind) for kind in kinds):
        yield f"{name} must be of the type {' or '.join(kinds)}."
    elif "enum" in rule and value not in rule["enum"]:
        yield f"{name} must be one of: {', '.join(map(_written, rule['enum']))}."
    elif isinstance(value, str) and len(value) > rule.get("maxLength", len(value)):
        yield f"{name} has {len(value)} characters. The limit is {rule['maxLength']}."
    elif rule.get("format") == "date" and not _is_day(value):
        yield f"{name} must be a day, such as 2026-03-31."
    elif "minimum" in rule and value < rule["minimum"]:
        yield f"{name} starts at {rule['minimum']}."
    elif isinstance(value, list) and "items" in rule:
        for number, one in enumerate(value, 1):
            yield from _problems_of(f"{name} number {number}", rule["items"], one)
    elif isinstance(value, dict) and "properties" in rule:
        yield from (f"{name}: {problem}" for problem in problems(rule, value))


def _written(choice):
    return choice if isinstance(choice, str) else json.dumps(choice)


def _is_day(text):
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _is(value, kind):
    return isinstance(value, _TYPES[kind]) and (kind == "boolean" or not isinstance(value, bool))
