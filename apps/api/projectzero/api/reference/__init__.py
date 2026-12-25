# SPDX-License-Identifier: AGPL-3.0-only

"""The public addresses, described for the programs that call them.

`operations()` has one dictionary for each address and method:

    id          one word for it, such as "get_projects_work_items"
    method      "GET"
    path        "/api/v1/projects/{project_id}/work-items"
    summary     {"en": …, "ar": …}, one sentence
    notes       {"en": …, "ar": …}, what one has to know besides, or None
    areas       the areas that a token needs, all of them; none for what every token may read
    level       "read" or "write", for these areas
    limited     whether a token that is limited to chosen places may use it
    parameters  [{"name", "in": "path", "query" or "header", "required", "schema", "about"}]; `about` like a summary,
                or None
    body        the JSON Schema of the body, or None
    body_type   its content type, or None
    example     a body that works, or None
    answer      {"status", "type", "schema"}; the schema is None for a file and for an answer without a body
    answers     all of them, when there may be several: one for each status and content type
    fields      the names of the fields of the answer, or of each of its `results`
    listed      whether the answer is a list in `results`
    paged       whether it takes `limit` and `cursor`, which `parameters` leaves out

`find(words)` has the ones that fit some words best, in English or Arabic.

The addresses come from `org/tokens/v1.py`, the sentences from `locale/…/api.json`, the bodies from the serializers of
the views, and the answers from what the tests have seen (`learned.json`).
"""

import math
import re
from collections import Counter
from functools import cache

from projectzero.api.reference import answers, by_hand, learned, names, notes, sent
from projectzero.core.i18n import LOCALES, catalogue
from projectzero.org.tokens.v1 import ROWS

# What people call it -> what it is called here.
_SAME = {
    "task": "work-item",
    "ticket": "work-item",
    "issue": "work-item",
    "item": "work-item",
    "page": "doc",
    "document": "doc",
    "sprint": "cycle",
    "status": "state",
    "tag": "label",
    "user": "person",
    "people": "person",
    "member": "person",
    "file": "attachment",
    "upload": "attachment",
    "worklog": "time",
}
_VERBS = {
    "GET": "get read list show see find count",
    "POST": "post create make new add start send",
    "PUT": "put set replace change update",
    "PATCH": "patch change update edit rename",
    "DELETE": "delete remove end",
}
_WORD = re.compile(r"[^\W_]+")


@cache
def operations():
    return [_operation(row) for row in ROWS.values()]


def _operation(row):
    key = names.key_of(row)
    seen = learned.everything().get(key) or {"answers": {}, "asked": [], "body": None, "checked": []}
    found, listed = answers.of(key, seen)
    found = found or [{"status": 200, "type": "application/json", "schema": None}]
    body = sent.body_of(key, seen)
    return {
        "id": names.operation_id(row),
        "method": row.method,
        "path": names.path_of(row),
        "summary": {locale: catalogue(locale, "api")[key] for locale in LOCALES},
        "notes": notes.by_address().get(key),
        "areas": list(row.areas),
        "level": row.level,
        "limited": row.limited,
        "parameters": _parameters(row, seen),
        "body": body,
        "body_type": body and ("multipart/form-data" if key in by_hand.FORMS else "application/json"),
        "example": by_hand.EXAMPLES.get(key),
        "answer": found[0],
        "answers": found,
        "fields": _fields(found[0]["schema"]),
        "listed": listed,
        "paged": listed and row.method == "GET",
    }


def _parameters(row, seen):
    path = [
        {"name": name, "in": "path", "required": True, "schema": schema, "about": by_hand.about(name)}
        for name, schema in names.parts(row.public)[1]
    ]
    return path + by_hand.query(names.key_of(row), seen)


def _fields(schema):
    schema = schema or {}
    inner = schema.get("properties", {}).get("results", schema)
    return sorted(inner.get("items", inner).get("properties", {}))


def _words(text):
    for word in _WORD.findall(text.lower()):
        word = word.removeprefix("ال") if len(word) > 4 else word
        short = word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word
        yield from _SAME.get(short, _SAME.get(word, short)).split("-")


@cache
def _index():
    """[(operation, {word: weight})], and in how many operations each word stands."""
    rows, times = [], Counter()
    for operation in operations():
        weights = Counter()
        for text, weight in (
            (operation["path"].removeprefix("/api/v1/"), 3),
            (operation["summary"]["en"], 2),
            (operation["summary"]["ar"], 2),
            (_VERBS[operation["method"]], 3),
            (" ".join(operation["areas"]), 1),
            (" ".join(operation["fields"]), 0.3),
        ):
            for word in set(_words(text)):
                weights[word] += weight
        times.update(weights.keys())
        rows.append((operation, weights))
    return rows, times


def find(words, limit=10):
    rows, times = _index()
    asked = {word for word in _words(words) if word in times}
    found = []
    for index, (operation, weights) in enumerate(rows):
        score = math.fsum(weights[word] * math.log(1 + len(rows) / times[word]) for word in asked)
        path = {word for word in _words(operation["path"].removeprefix("/api/v1/")) if not word.endswith("id")}
        # Of two that have the words, the one that has little else is the more ordinary one.
        found.append((score * (0.3 + len(path & asked) / len(path)), -index, index))
    return [rows[index][0] for score, _, index in sorted(found, reverse=True)[:limit] if score > 0]
