# SPDX-License-Identifier: AGPL-3.0-only

"""The answers a person sends, checked against the version they saw.

    kept, wrong = values.read(definition, given, people=…, files=…)

`wrong` is `{ID of the question: code}`. An answer to a question that was hidden is left out, whatever it is, and so is
one to a question that the form does not have.
"""

import re
import unicodedata
from datetime import date
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email

from projectzero.forms import rules
from projectzero.forms.definition import MOST_TEXT, OTHER, SECTION, UNSEEN, is_number

MOST_OTHER = 500
_web = URLValidator(schemes=["http", "https"])
_PHONE = re.compile(r"\+?[\d\s()./-]{5,30}")
_LETTERS = {"letters": "LM", "digits": "N", "letters_digits": "LMN"}


class Wrong(ValueError):
    pass


def read(definition, given, *, people, files):
    """`people(ids)` and `files(question, ids)` give those of the IDs that this person may name."""
    items = definition["items"]
    given = {key: value for key, value in given.items() if rules.given(value)}
    found, wrong = {}, {}
    for item in items:
        if item["type"] != SECTION and item["id"] in given:
            try:
                found[item["id"]] = _READ[item["type"]](item, given[item["id"]], people, files)
            except Wrong as error:
                wrong[item["id"]] = str(error)
    # What does not fit is no answer yet, so a rule about it cannot hold.
    seen = rules.shown(items, found)
    by_id = {item["id"]: item for item in items}
    for id in seen:
        item = by_id[id]
        if item["type"] != SECTION and item["required"] and id not in wrong and not rules.given(found.get(id)):
            wrong[id] = "required"
    kept = {id: found[id] for id in seen if id in found}
    return kept, {id: code for id, code in wrong.items() if id in seen}


def _text(item, value, *_):
    if not isinstance(value, str):
        raise Wrong("text")
    value = UNSEEN.sub("", value.replace("\r\n", "\n")).strip()
    try:
        size = len(value.encode())
    except UnicodeEncodeError:
        raise Wrong("text") from None
    if len(value) > (item.get("longest") or MOST_TEXT) or size > MOST_TEXT:
        raise Wrong("too_long")
    if value and len(value) < (item.get("shortest") or 0):
        raise Wrong("too_short")
    return value


def _short_text(item, value, *_):
    value = _text(item, " ".join(value.split()) if isinstance(value, str) else value)
    if len(value) > 1000:
        raise Wrong("too_long")
    if allowed := _LETTERS.get(item["pattern"]):
        if not all(one in " '’-" or unicodedata.category(one)[0] in allowed for one in value):
            raise Wrong(item["pattern"])
    return value


def _checked_by(check, code):
    def read(item, value, *_):
        value = _short_text({"pattern": None}, value)
        try:
            check(value)
        except ValidationError:
            raise Wrong(code) from None
        return value

    return read


def _phone(item, value, *_):
    value = _short_text({"pattern": None}, value)
    if not _PHONE.fullmatch(value) or sum(one.isdecimal() for one in value) < 5:
        raise Wrong("phone")
    return value


def _option(item, value):
    if isinstance(value, dict):
        if not item["other"] or value.keys() != {OTHER}:
            raise Wrong("option")
        text = _short_text({"pattern": None}, value[OTHER])
        if not text:
            raise Wrong("other")
        if len(text) > MOST_OTHER:
            raise Wrong("too_long")
        return {OTHER: text}
    if not isinstance(value, str) or value not in {option["id"] for option in item["options"]}:
        raise Wrong("option")
    return value


def _choice(item, value, *_):
    return _option(item, value)


def _choices(item, value, *_):
    if not isinstance(value, list) or len(value) > len(item["options"]) + 1:
        raise Wrong("option")
    found = [_option(item, one) for one in value]
    names = [OTHER if isinstance(one, dict) else one for one in found]
    if len(set(names)) < len(names):
        raise Wrong("option")
    if item["low"] and len(found) < item["low"]:
        raise Wrong("too_few")
    if item["high"] and len(found) > item["high"]:
        raise Wrong("too_many")
    return found


def _yes_no(item, value, *_):
    if not isinstance(value, bool):
        raise Wrong("option")
    return value


def _number(item, value, *_):
    if not is_number(value) or value != value:
        raise Wrong("number")
    if item.get("whole") or item["type"] != "number":
        if value != int(value):
            raise Wrong("whole")
        value = int(value)
    if item.get("low") is not None and value < item["low"]:
        raise Wrong("too_small")
    if item.get("high") is not None and value > item["high"]:
        raise Wrong("too_large")
    return value


def _stars(item, value, *_):
    return _number(item | {"low": 1}, value)


def _date(item, value, *_):
    try:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError
    except ValueError:
        raise Wrong("date") from None
    if item["low"] and value < item["low"]:
        raise Wrong("too_early")
    if item["high"] and value > item["high"]:
        raise Wrong("too_late")
    return value


def _time(item, value, *_):
    if not isinstance(value, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
        raise Wrong("time")
    return value


def _ranking(item, value, *_):
    ids = [option["id"] for option in item["options"]]
    if not isinstance(value, list) or not all(isinstance(one, str) for one in value) or sorted(value) != sorted(ids):
        raise Wrong("order")
    return value


def _table(item, value, *_):
    rows, columns = ([row["id"] for row in item[name]] for name in ("rows", "columns"))
    if not isinstance(value, dict) or value.keys() - set(rows):
        raise Wrong("option")
    found = {}
    for row in rows:
        chosen = value.get(row)
        if not rules.given(chosen):
            continue
        each = chosen if item["several"] else [chosen]
        if not isinstance(each, list) or len(each) > len(columns):
            raise Wrong("option")
        if any(not isinstance(one, str) or one not in columns for one in each) or len(set(each)) < len(each):
            raise Wrong("option")
        found[row] = chosen
    if item["required"] and len(found) < len(rows):
        raise Wrong("rows")
    return found


def _ids(value, most):
    if not isinstance(value, list) or len(value) > most:
        raise Wrong("option")
    try:
        ids = [str(UUID(one)) for one in value]
    except (ValueError, TypeError, AttributeError):
        raise Wrong("option") from None
    return list(dict.fromkeys(ids))


def _file(item, value, people, files):
    ids = _ids(value, item["most"])
    if set(ids) != files(item["id"], ids):
        raise Wrong("file")
    return ids


def _person(item, value, people, files):
    ids = _ids([value], 1)
    if set(ids) != people(ids):
        raise Wrong("person")
    return ids[0]


_READ = {
    "short_text": _short_text,
    "long_text": _text,
    "choice": _choice,
    "dropdown": _choice,
    "choices": _choices,
    "yes_no": _yes_no,
    "number": _number,
    "scale": _number,
    "stars": _stars,
    "date": _date,
    "time": _time,
    "ranking": _ranking,
    "table": _table,
    "email": _checked_by(validate_email, "email"),
    "phone": _phone,
    "link": _checked_by(_web, "link"),
    "file": _file,
    "person": _person,
}
