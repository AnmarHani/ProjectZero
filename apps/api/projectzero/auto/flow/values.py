# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The small language of `{{ path | filter: argument }}`.

A path is read from data that a run has stored, and nothing else can be reached: there is no code in it and no call
into the server. What is missing is empty, never an error. A result is never read as an expression again.
"""

import json
import math
import re
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import NamedTuple
from urllib.parse import quote

from projectzero.auto.registry import Bad
from projectzero.core import calendar, zones
from projectzero.core.middleware import too_deep

MOST_EXPRESSIONS = 200
MOST_TEXT = 64 * 1024
MOST_DATA = 256 * 1024
# Deeper than any data that a person can point at.
DEEPEST = 50
_LONGEST = 2000

_NAME = re.compile(r"[\w-]+")
_INDEX = re.compile(r"\[\s*(\d{1,6})\s*\]")
_KEY = re.compile(r"""\[\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*\]""")
_LITERAL = re.compile(r"""("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(-?\d{1,15}(?:\.\d{1,10})?)(?![\w.])|(true|false)\b""")
_SPACE = re.compile(r"\s*")
_ESCAPE = re.compile(r"\\(.)", re.DOTALL)
_NUMBER = re.compile(r"\s*-?\d{1,18}(?:\.\d{1,18})?\s*")
_LARGEST = Decimal(10) ** 15
_DATE_PARTS = re.compile(r"YYYY|YY|MM|M|DD|D|HH|H|mm|ss")


class Expression(NamedTuple):
    # A tuple of names and positions, or None when it begins with a text in quotes.
    path: tuple | None
    literal: object
    filters: tuple


def parse(text):
    """The parts of a text: plain texts and expressions. `Bad` when one of them cannot be read."""
    return _parse(text) if "{{" in text else ((text,) if text else ())


@lru_cache(maxsize=256)
def _parse(text):
    parts, at, found = [], 0, 0
    while (start := text.find("{{", at)) >= 0:
        found += 1
        if found > MOST_EXPRESSIONS:
            raise Bad("too_many_expressions")
        if start > at:
            parts.append(text[at:start])
        # The window keeps one broken expression from reading the rest of a long text.
        expression, length = _expression(text[start + 2 : start + 2 + _LONGEST])
        parts.append(expression)
        at = start + 2 + length
    if at < len(text):
        parts.append(text[at:])
    return tuple(parts)


def _expression(text):
    at = _SPACE.match(text).end()
    path, literal = None, None
    if (quoted := _LITERAL.match(text, at)) and quoted[1]:
        literal, at = _value(quoted), quoted.end()
    else:
        path, at = _path(text, at)
    filters = []
    while True:
        at = _SPACE.match(text, at).end()
        if text.startswith("}}", at):
            return Expression(path, literal, tuple(filters)), at + 2
        if not text.startswith("|", at):
            raise Bad("bad_expression")
        made, at = _filter(text, at + 1)
        filters.append(made)


def _path(text, at):
    if not (first := _NAME.match(text, at)):
        raise Bad("bad_expression")
    path, at = [first[0]], first.end()
    while True:
        if index := _INDEX.match(text, at):
            path.append(int(index[1]))
            at = index.end()
        elif key := _KEY.match(text, at):
            path.append(_quoted(key[1]))
            at = key.end()
        elif text.startswith(".", at) and (name := _NAME.match(text, at + 1)):
            path.append(name[0])
            at = name.end()
        else:
            return tuple(path), at
        if len(path) > DEEPEST:
            raise Bad("bad_expression")


def _filter(text, at):
    name = _NAME.match(text, _SPACE.match(text, at).end())
    if not name or name[0] not in FILTERS:
        raise Bad("unknown_filter")
    at, given = _SPACE.match(text, name.end()).end(), []
    if text.startswith(":", at):
        while True:
            literal = _LITERAL.match(text, _SPACE.match(text, at + 1).end())
            if not literal:
                raise Bad("bad_expression")
            given.append(_value(literal))
            at = _SPACE.match(text, literal.end()).end()
            if not text.startswith(",", at):
                break
    _, kinds = FILTERS[name[0]]
    if len(given) != len(kinds) or not all(isinstance(each, kind) for each, kind in zip(given, kinds)):
        raise Bad("bad_filter_value")
    return (name[0], tuple(given)), at


def _value(literal):
    if literal[1]:
        return _quoted(literal[1])
    if literal[2]:
        return plain(Decimal(literal[2]))
    return literal[3] == "true"


def _quoted(text):
    return _ESCAPE.sub(lambda found: {"n": "\n", "t": "\t"}.get(found[1], found[1]), text[1:-1])


def expressions(value):
    """Every expression in a parameter, also inside lists and objects."""
    return [part for text in _texts(value) for part in parse(text) if isinstance(part, Expression)]


def _texts(value):
    waiting = [value]
    while waiting:
        each = waiting.pop()
        if isinstance(each, str):
            yield each
        elif isinstance(each, dict):
            waiting.extend(each.values())
        elif isinstance(each, list):
            waiting.extend(each)


def is_templated(value):
    return any("{{" in text for text in _texts(value))


def render(value, find):
    """The parameter with its expressions worked out. `find(path)` reads a path. Keys of objects stay as they are.
    All expressions together may give no more than one of them alone."""
    left = MOST_DATA

    def worked_out(value):
        nonlocal left
        if isinstance(value, dict):
            return {key: worked_out(each) for key, each in value.items()}
        if isinstance(value, list):
            return [worked_out(each) for each in value]
        if not isinstance(value, str) or "{{" not in value:
            return value
        made = _rendered(parse(value), find)
        left -= weight(made)
        if left < 0:
            raise Bad("value_too_large")
        return made

    return worked_out(value)


def _rendered(parts, find):
    if len(parts) == 1:
        return limited(_evaluate(parts[0], find))
    texts, length = [], 0
    for part in parts:
        texts.append(part if isinstance(part, str) else as_text(_evaluate(part, find)))
        length += len(texts[-1])
        if length > MOST_TEXT:
            raise Bad("value_too_large")
    return limited("".join(texts))


def template(text):
    """JSON with expressions in its texts, or one expression alone, as data. `Bad` when it is neither."""
    try:
        return read_json(text)
    except ValueError:
        parts = parse(text.strip())
    if len(parts) == 1 and isinstance(parts[0], Expression):
        return text.strip()
    raise Bad("bad_json")


def address(text, find):
    """An address with its values. What it begins with is taken as it is. Later, a value is one piece of the name, the
    path or the query, and whoever sent it cannot lead the call somewhere else."""
    if not isinstance(text, str):
        return text
    made = ""
    for part in parse(text):
        if isinstance(part, str):
            made += part
            continue
        found = as_text(_evaluate(part, find))
        if made:
            is_in_name = "/" not in made.partition("://")[2]
            found = quote(found, safe="")
            # Two dots alone would go up in the path, and one in the name would lead to another server.
            if is_in_name or not found.strip("."):
                found = found.replace(".", "%2E")
        made += found
    return limited(made)


def limited(value):
    if isinstance(value, str) and len(value.encode("utf-8", "replace")) > MOST_TEXT or weight(value) > MOST_DATA:
        raise Bad("value_too_large")
    return value


def weight(value):
    """How many bytes it takes as JSON."""
    return len(json.dumps(value, ensure_ascii=False).encode("utf-8", "replace"))


def _evaluate(expression, find):
    value = expression.literal if expression.path is None else find(expression.path)
    for name, given in expression.filters:
        value = FILTERS[name][0](value, *given)
        if isinstance(value, str) and len(value) > MOST_TEXT:
            raise Bad("value_too_large")
    return value


def follow(value, path):
    """What a path leads to in stored data. A name on a list gives that part of each of its entries."""
    for part in path:
        if isinstance(part, int):
            value = value[part] if isinstance(value, list) and part < len(value) else None
        elif isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list):
            value = [each[part] for each in value if isinstance(each, dict) and each.get(part) is not None]
        else:
            return None
    return value


def as_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return f"{Decimal(repr(value)):f}".removesuffix(".0") if math.isfinite(value) else ""
    if isinstance(value, list):
        return ", ".join(as_text(each) for each in value)
    return json.dumps(value, ensure_ascii=False)


def number(value):
    """A Decimal, or None for what is no number. Digits in a text count, because fields store numbers that way."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    text = value if isinstance(value, str) else repr(value)
    found = Decimal(text) if _NUMBER.fullmatch(text) else None
    if found is None and isinstance(value, float) and math.isfinite(value):
        found = Decimal(text)
    return found if found is not None and abs(found) < _LARGEST else None


def plain(found):
    """As JSON has it."""
    if found is None or abs(found) >= _LARGEST:
        return None
    return int(found) if found == found.to_integral_value() else float(found)


def moment(value):
    """A date, a date with a time in the organization's time zone, or None."""
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        if len(value.strip()) == 10:
            return date.fromisoformat(value.strip())
        found = datetime.fromisoformat(value.strip())
        zone = zones.organization()
        return found.astimezone(zone) if found.tzinfo else found.replace(tzinfo=zone)
    except (ValueError, OverflowError):
        return None


def storable(value, deepest=DEEPEST):
    """Outside data as the database can keep it: no endless number, no broken text, and nothing deeper than a person can
    point at."""
    if isinstance(value, dict):
        return {storable(str(key)): storable(each, deepest - 1) for key, each in value.items()} if deepest else None
    if isinstance(value, list | tuple):
        return [storable(each, deepest - 1) for each in value] if deepest else None
    if isinstance(value, str):
        return value.replace("\0", "").encode("utf-8", "replace").decode()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) >= 10**30:
        return str(value)[:40]
    return value


def clip(value, most=MOST_DATA):
    """The value as it is stored. What is too much is cut and marked, first long texts and then long lists."""
    value = storable(value)
    if weight(value) <= most:
        return value
    for longest, entries in ((4000, 1000), (1000, 200), (200, 100), (100, 20), (50, 5)):
        cut = _shorter(value, longest, entries)
        if weight(cut) <= most - 20:
            return {**cut, "_cut": True} if isinstance(cut, dict) else cut
    return {"_cut": True}


def _shorter(value, longest, entries):
    if isinstance(value, dict):
        return {key[:100]: _shorter(each, longest, entries) for key, each in list(value.items())[: entries * 2]}
    if isinstance(value, list):
        return [_shorter(each, longest, entries) for each in value[:entries]]
    return value[:longest] if isinstance(value, str) else value


# The filters.


def _default(value, other):
    return other if value in (None, "", [], {}) else value


def _cut(value, most):
    text = as_text(value)
    return text if len(text) <= most else text[: max(most - 1, 0)].rstrip() + "…" if most > 0 else ""


def _replace(value, old, new):
    text = as_text(value)
    if not old:
        return text
    if len(text) + text.count(old) * (len(new) - len(old)) > MOST_TEXT:
        raise Bad("value_too_large")
    return text.replace(old, new)


def _split(value, at):
    text = as_text(value)
    return [part.strip() for part in (text.split(at) if at else list(text))] if text else []


def _join(value, between):
    texts = [as_text(each) for each in value] if isinstance(value, list) else [as_text(value)]
    if sum(map(len, texts)) + len(between) * len(texts) > MOST_TEXT:
        raise Bad("value_too_large")
    return between.join(texts)


def _count(value):
    return len(value) if isinstance(value, list | dict | str) else 0 if value is None else 1


def _calculate(work):
    def calculated(value, by):
        left, right = number(value), number(by)
        return None if left is None or right is None else plain(work(left, right))

    return calculated


def _round(value, places):
    found = number(value)
    if found is None or not 0 <= places <= 10:
        return None
    return plain(found.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP))


def _date(value, form):
    when = moment(value)
    if when is None:
        return None
    hour, minute, second = (when.hour, when.minute, when.second) if isinstance(when, datetime) else (0, 0, 0)
    parts = {"YYYY": f"{when.year:04}", "YY": f"{when.year % 100:02}", "MM": f"{when.month:02}", "M": str(when.month)}
    parts |= {"DD": f"{when.day:02}", "D": str(when.day), "HH": f"{hour:02}", "H": str(hour)}
    parts |= {"mm": f"{minute:02}", "ss": f"{second:02}"}
    return _DATE_PARTS.sub(lambda found: parts[found[0]], form[:100])


def _add_days(value, days):
    when = moment(value)
    try:
        return when and (when + timedelta(days=days)).isoformat()
    except OverflowError:
        return None


def _add_workdays(value, days):
    when = moment(value)
    if when is None or abs(days) > 1000:
        return None
    try:
        return _later_workday(when, days).isoformat()
    except OverflowError:
        return None


def _later_workday(when, days):
    """The working day so many working days later, or earlier for less than none."""
    week, one = calendar.working_week(), timedelta(days=1 if days >= 0 else -1)
    left = abs(days)
    # Holidays can fill a long time, but not for ever.
    for _ in range(5000):
        if not left:
            break
        when += one
        day = when.date() if isinstance(when, datetime) else when
        left -= week.is_working_day(day)
    return when


def _json(value):
    return json.dumps(value, ensure_ascii=False)


def read_json(text):
    """Text from outside as data, or `ValueError`."""

    def refuse(_):
        raise ValueError

    if too_deep(text if isinstance(text, bytes) else text.encode()):
        raise ValueError
    try:
        return storable(json.loads(text, parse_constant=refuse))
    except RecursionError:
        raise ValueError from None


def _from_json(value):
    try:
        return read_json(as_text(value))
    except ValueError:
        return None


def _text_with(change):
    return lambda value: None if value is None else change(as_text(value))


_ANY = (str, int, float, bool)
_NUMERIC = (int, float)
FILTERS = {
    "default": (_default, (_ANY,)),
    "upper": (_text_with(str.upper), ()),
    "lower": (_text_with(str.lower), ()),
    "trim": (_text_with(str.strip), ()),
    "cut": (_cut, (int,)),
    "replace": (_replace, (str, str)),
    "split": (_split, (str,)),
    "join": (_join, (str,)),
    "first": (lambda value: value[0] if isinstance(value, list) and value else None, ()),
    "last": (lambda value: value[-1] if isinstance(value, list) and value else None, ()),
    "count": (_count, ()),
    "round": (_round, (int,)),
    "plus": (_calculate(lambda left, right: left + right), (_NUMERIC,)),
    "minus": (_calculate(lambda left, right: left - right), (_NUMERIC,)),
    "times": (_calculate(lambda left, right: left * right), (_NUMERIC,)),
    "divide": (_calculate(lambda left, right: left / right if right else None), (_NUMERIC,)),
    "date": (_date, (str,)),
    "add_days": (_add_days, (int,)),
    "add_workdays": (_add_workdays, (int,)),
    "json": (_json, ()),
    "from_json": (_from_json, ()),
}
