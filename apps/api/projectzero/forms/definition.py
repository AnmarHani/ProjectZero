# SPDX-License-Identifier: AGPL-3.0-only

"""What a form is made of, checked in two steps.

`clean` says what a saved draft may hold: known types, known settings, no more than fits. `problems` says what keeps a
draft from being published, such as a question without a title or a rule that asks about a later question. A draft is
saved while somebody is in the middle of it, so it may have such problems and still is kept.
"""

import re
from typing import Any, NamedTuple
from urllib.parse import urlsplit
from uuid import UUID

from projectzero.core.errors import Invalid

MOST_ITEMS = 200
MOST_OPTIONS = 200
MOST_ROWS = 50
MOST_COLUMNS = 20
MOST_CONDITIONS = 10
MOST_POINTS = 1000
# The answer to a long text, and so the most that may be asked for.
MOST_TEXT = 64 * 1024
MOST_FILES = 5
LARGEST_NUMBER = 10**15
OTHER = "other"

CHOICES = ("choice", "dropdown", "choices")
NUMBERS = ("number", "scale", "stars")
TEXTS = ("short_text", "long_text", "email", "phone", "link")
# Only of somebody who is signed in.
OF_A_PERSON = ("file", "person")
PATTERNS = ("letters", "digits", "letters_digits")
FILE_KINDS = ("any", "images", "documents")

# It begins with a letter, because the database takes a number for a place in a list.
ID = re.compile(r"[a-z][a-z0-9]{3,23}")
ID_ONLY = rf"^(?:{ID.pattern})\Z"
# What no file of a spreadsheet can hold.
UNSEEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
_DATE = re.compile(r"\d{4}-\d\d-\d\d")
_TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


class Wrong(ValueError):
    """A value that no window of ours sends. Its text is a path, for whoever writes a program."""


def _fail(what="value"):
    raise Wrong(what)


def text(most, lines=True):
    def read(value):
        if not isinstance(value, str) or len(value) > most:
            _fail("text")
        value = UNSEEN.sub("", value)
        try:
            value.encode()
        except UnicodeEncodeError:
            _fail("text")
        return value.strip() if lines else " ".join(value.split())

    return read


def _one_of(*known):
    return lambda value: value if isinstance(value, str) and value in known else _fail("choice")


def _flag(value):
    return value if isinstance(value, bool) else _fail("flag")


def _id(value):
    return value if isinstance(value, str) and ID.fullmatch(value) else _fail("id")


def is_number(value):
    return isinstance(value, int | float) and not isinstance(value, bool) and abs(value) <= LARGEST_NUMBER


def _number(value):
    return value if is_number(value) else _fail("number")


def _whole(low, high):
    return lambda value: value if type(value) is int and low <= value <= high else _fail("whole number")


def _matching(pattern):
    return lambda value: value if isinstance(value, str) and pattern.fullmatch(value) else _fail("format")


def _maybe(read):
    return lambda value: None if value is None else read(value)


def _uuid(value):
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        _fail("id")


def _list(read, most):
    def each(value):
        if not isinstance(value, list) or len(value) > most:
            _fail("list")
        return [read(one) for one in value]

    return each


def _labels(most):
    """Options, rows and columns: `[{"id", "label"}]`, each ID once."""

    def read(value):
        rows = _list(lambda row: _keys(row, {"id": (_id, None), "label": (text(500, lines=False), "")}), most)(value)
        ids = [row["id"] for row in rows]
        if len(set(ids)) < len(ids) or OTHER in ids:
            _fail("id")
        return rows

    return read


def _keys(value, known):
    """Exactly the known keys. `known` is {key: (how to read it, what it is when it is left out)}."""
    if not isinstance(value, dict) or value.keys() - known.keys():
        _fail("keys")
    found = {}
    for key, (read, default) in known.items():
        try:
            found[key] = read(value[key]) if key in value else default() if callable(default) else default
        except Wrong as wrong:
            raise Wrong(f"{key}.{wrong}") from None
    if found.get("id", "") is None:
        _fail("id")
    return found


OPS = ("answered", "empty", "is", "is_not", "contains", "at_least", "at_most")


def _operand(value):
    """What a condition compares with: a text, a number, yes or no, or the IDs of options."""
    if value is None or isinstance(value, bool) or is_number(value):
        return value
    return _list(_id, MOST_OPTIONS)(value) if isinstance(value, list) else text(500)(value)


def _rule(value):
    condition = {"question": (_id, None), "op": (_one_of(*OPS), "is"), "value": (_operand, None)}
    known = {
        "match": (_one_of("all", "any"), "all"),
        "conditions": (_list(lambda one: _keys(one, condition), MOST_CONDITIONS), list),
    }
    found = _keys(value, known)
    if any(one["question"] is None for one in found["conditions"]):
        _fail("question")
    return found if found["conditions"] else None


class Setting(NamedTuple):
    read: Any
    default: Any = None


_BOUNDS = {"low": Setting(_maybe(_number)), "high": Setting(_maybe(_number))}
_DATES = {"low": Setting(_maybe(_matching(_DATE))), "high": Setting(_maybe(_matching(_DATE)))}
_LENGTH = {
    "shortest": Setting(_maybe(_whole(0, MOST_TEXT))),
    "longest": Setting(_maybe(_whole(1, MOST_TEXT))),
}
_CHOICE = {"options": Setting(_labels(MOST_OPTIONS), list), "other": Setting(_flag, False)}
_OPTION_IDS = _list(_id, MOST_OPTIONS)
_POINTS = Setting(_whole(0, MOST_POINTS), 1)

# Type -> its own settings. With `right`, it can be a question of a quiz.
TYPES = {
    "short_text": {
        **_LENGTH,
        "pattern": Setting(_maybe(_one_of(*PATTERNS))),
        "right": Setting(_maybe(_list(text(500, lines=False), 20))),
    },
    "long_text": _LENGTH,
    "choice": _CHOICE | {"right": Setting(_maybe(_OPTION_IDS))},
    "dropdown": _CHOICE | {"right": Setting(_maybe(_OPTION_IDS))},
    "choices": _CHOICE
    | {
        "low": Setting(_maybe(_whole(1, MOST_OPTIONS))),
        "high": Setting(_maybe(_whole(1, MOST_OPTIONS))),
        "right": Setting(_maybe(_OPTION_IDS)),
    },
    "yes_no": {"right": Setting(_maybe(_flag))},
    "number": _BOUNDS | {"whole": Setting(_flag, False), "right": Setting(_maybe(_number))},
    "date": _DATES,
    "time": {},
    "scale": {
        "low": Setting(_whole(0, 1), 1),
        "high": Setting(_whole(2, 10), 5),
        "low_label": Setting(text(100, lines=False), ""),
        "high_label": Setting(text(100, lines=False), ""),
    },
    "stars": {"high": Setting(_whole(3, 10), 5)},
    "ranking": {"options": Setting(_labels(20), list)},
    "table": {
        "rows": Setting(_labels(MOST_ROWS), list),
        "columns": Setting(_labels(MOST_COLUMNS), list),
        "several": Setting(_flag, False),
    },
    "email": {},
    "phone": {},
    "link": {},
    "file": {"most": Setting(_whole(1, MOST_FILES), 1), "kinds": Setting(_one_of(*FILE_KINDS), "any")},
    "person": {},
    "section": {"picture": Setting(_maybe(_uuid))},
}
SECTION = "section"


def _item(value):
    kind = value.get("type") if isinstance(value, dict) else None
    if not isinstance(kind, str) or kind not in TYPES:
        _fail("type")
    known = {
        "id": (_id, None),
        "type": (str, kind),
        "title": (text(1000), ""),
        "help": (text(10_000 if kind == SECTION else 2000), ""),
        "show_if": (_maybe(_rule), None),
        **TYPES[kind],
    }
    if kind != SECTION:
        known |= {"required": (_flag, False), "end_if": (_maybe(_rule), None)}
    if "right" in known:
        known["points"] = _POINTS
    return _keys(value, known)


_FORM = {
    "title": (text(300, lines=False), ""),
    "description": (text(5000), ""),
    "language": (_one_of("en", "ar"), "en"),
    "color": (_maybe(_matching(_COLOR)), None),
    # All questions under each other, or one at a time.
    "paging": (_one_of("all", "one"), "all"),
    # None, or when the result of the quiz is shown.
    "quiz": (_maybe(_one_of("at_once", "later")), None),
    "end": (
        lambda value: _keys(value, {"text": (text(2000), ""), "url": (text(1000), "")}),
        lambda: {"text": "", "url": ""},
    ),
    "items": (_list(_item, MOST_ITEMS), list),
}


def clean(value):
    """The draft as it is saved, with every setting in it. Refuses what no draft may hold."""
    try:
        found = _keys(value, _FORM)
        ids = [item["id"] for item in found["items"]]
        if len(set(ids)) < len(ids):
            _fail("items.id")
    except Wrong as wrong:
        raise Invalid("invalid_form", {"path": str(wrong)}, message_key="forms.invalid_form") from None
    return found


def empty(language):
    return clean({"language": language})


def questions(definition):
    return [item for item in definition["items"] if item["type"] != SECTION]


def problems(definition, settings):
    """`[{"item": ID or None, "code": …}]`, in the order of the questions. Nothing is published before this is empty."""
    found = []

    def say(item, code):
        found.append({"item": item and item["id"], "code": code})

    if not definition["title"]:
        say(None, "no_title")
    if not questions(definition):
        say(None, "no_questions")
    url = definition["end"]["url"]
    if url and not _leads_somewhere(url):
        say(None, "end_url")
    earlier = {}
    for item in definition["items"]:
        kind = item["type"]
        if kind != SECTION and not item["title"]:
            say(item, "no_question")
        for name, least in (("options", 2), ("rows", 1), ("columns", 2)):
            if name in item:
                labels = [row["label"].casefold() for row in item[name]]
                if len(labels) < least:
                    say(item, f"few_{name}")
                elif not all(labels):
                    say(item, "no_label")
                elif len(set(labels)) < len(labels):
                    say(item, "same_label")
        for low, high in (("low", "high"), ("shortest", "longest")):
            if item.get(low) is not None and item.get(high) is not None and item[low] > item[high]:
                say(item, "range")
        if kind == "choices" and (item["low"] or 0) > len(item["options"]) + item["other"]:
            say(item, "range")
        if kind in OF_A_PERSON and settings["who"] == "anybody":
            say(item, "needs_sign_in")
        if kind == "file" and settings["anonymous"]:
            # What is in a file, and its name, often says whose it is.
            say(item, "anonymous_file")
        if item["show_if"] and (code := _rule_problem(item["show_if"], earlier)):
            say(item, code)
        earlier[item["id"]] = item
        if item.get("end_if") and (code := _rule_problem(item["end_if"], earlier)):
            say(item, code)
    return found


def _leads_somewhere(url):
    try:
        parts = urlsplit(url)
        return (
            parts.scheme in ("http", "https") and bool(parts.hostname) and parts.port != 0 and not re.search(r"\s", url)
        )
    except ValueError:  # A port that is no number, for example.
        return False


def _rule_problem(rule, earlier):
    """A rule asks only about what was answered before."""
    for condition in rule["conditions"]:
        item = earlier.get(condition["question"])
        if item is None or item["type"] == SECTION:
            return "rule_order"
        if condition["op"] not in OPS_OF.get(item["type"], ("answered", "empty")):
            return "rule_value"
        if condition["op"] not in ("answered", "empty") and not _comparable(item, condition["value"]):
            return "rule_value"
    return None


OPS_OF = {
    **dict.fromkeys((*CHOICES, "yes_no"), ("is", "is_not", "answered", "empty")),
    **dict.fromkeys((*NUMBERS, "date", "time"), ("is", "is_not", "at_least", "at_most", "answered", "empty")),
    **dict.fromkeys(TEXTS, ("is", "is_not", "contains", "answered", "empty")),
}


def _comparable(item, value):
    kind = item["type"]
    if kind in CHOICES:
        ids = {row["id"] for row in item["options"]} | ({OTHER} if item["other"] else set())
        return isinstance(value, list) and bool(value) and ids.issuperset(value)
    if kind == "yes_no":
        return isinstance(value, bool)
    if kind in NUMBERS:
        return is_number(value)
    if kind in ("date", "time"):
        return isinstance(value, str) and bool((_DATE if kind == "date" else _TIME).fullmatch(value))
    return isinstance(value, str) and bool(value)


def shown_to_all(definition):
    """The form without what only its editors may know: the right answers of a quiz, and where it leads at the end."""
    hidden = {"right"} if definition["quiz"] else {"right", "points"}
    return {
        **{key: definition[key] for key in ("title", "description", "language", "paging", "quiz")},
        "items": [{key: value for key, value in item.items() if key not in hidden} for item in definition["items"]],
    }
