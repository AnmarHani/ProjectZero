# SPDX-License-Identifier: AGPL-3.0-only

"""The addresses for programs, for everything that the other tools do not cover: searched, and called."""

import json
from functools import cache
from itertools import accumulate, pairwise
from urllib.parse import parse_qsl

from projectzero.ai.spelling import DIGITS
from projectzero.api.reference import find
from projectzero.api.reference.text import terse
from projectzero.core import by_token
from projectzero.mcp.answers import MOST, size
from projectzero.mcp.calls import ROWS, Stop, deletes, refusal
from projectzero.mcp.names import code_in, id_in
from projectzero.org.tokens.outside import closer
from projectzero.org.tokens.v1 import PREFIX
from projectzero.org.tokens.v1 import ROWS as ROWS_OF_THE_TABLE

MOST_FOUND = 8
# Characters of an answer that our own words may take.
ASIDE = 500
WITH_LIMIT = "~"
# Characters of one description, as a body can have a hundred fields, and of all that is described in full.
LONGEST, ROOM = 1_500, 12_000


def look_up(names, given):
    fitting = find(given["words"], limit=40)
    open_ones = [one for one in fitting if _is_open(one)]
    closed = [one for one in fitting[:MOST_FOUND] if one not in open_ones]
    if not fitting:
        return {"addresses": [], "next": "Nothing fits. Try other words in English, such as: move cycle, list labels."}
    needed = sorted({f"{area} ({one['level']})" for one in closed for area in one["areas"]})
    shown, room = [], ROOM
    for operation in open_ones[:MOST_FOUND]:
        one = _described(operation)
        size = len(json.dumps(one, ensure_ascii=False))
        # The best one is whole. Of those that no longer fit, the agent learns that they are there.
        fits = size <= room or not shown
        shown.append(one if fits else {key: one[key] for key in ("method", "path", "about", "deletes") if key in one})
        room -= size if fits else 0
    return {
        "addresses": shown,
        "next": "Call one with call_api. Where braces stand put an ID, a code like CAFE or a reference like CAFE-12.",
        "closed_to_this_token": f"Others fit too and need: {', '.join(needed)}." if closed else None,
    }


def _is_open(operation):
    used = by_token.current()
    given = all(by_token.allows(area, operation["level"]) for area in operation["areas"])
    return given and (used.places is None or operation["limited"])


def _described(operation):
    query = [
        f"{one['name']}{'' if one['required'] else '?'}: {terse(one['schema'])}"
        for one in operation["parameters"]
        if one["in"] == "query"
    ]
    if operation["paged"]:
        query += ["limit?: int", "cursor?: string"]
    said = {
        "method": operation["method"],
        "path": operation["path"].removeprefix(f"/{PREFIX}"),
        "about": operation["summary"]["en"],
        "deletes": "yes: ask the person first" if deletes(operation) else None,
        "notes": operation["notes"] and operation["notes"]["en"],
        "query": _part(", ".join(query)),
        "body": _part(terse(operation["body"])) if operation["body"] else None,
        "example": operation["example"],
        "answers_with": _part(", ".join(operation["fields"])),
    }
    return {key: value for key, value in said.items() if value is not None}


def _part(text):
    return f"{text[:LONGEST]} … (and more)" if len(text) > LONGEST else text or None


def call(names, given):
    names.calls.may_delete = given.get("agreed") is True
    path, _, more = given["path"].partition("?")
    path, method = _path(names, path), given["method"]
    query = dict(parse_qsl(more)) | (given.get("query") or {})
    query = {name: value for name, value in query.items() if value not in (None, "")}
    if method != "GET":
        status, data = _asked(names, method, path, query, given.get("body"))
        return {"status": status, "content": data, "whole": True}

    # Some cursors count pages, so each goes with the limit of the page that gave it, whatever comes with it now.
    limit, _, cursor = str(query.pop("cursor", "")).rpartition(WITH_LIMIT)
    limit = limit or query.get("limit", ROWS)

    def rows(limit, cursor):
        return _asked(names, "GET", path, query | {"limit": limit} | ({"cursor": cursor} if cursor else {}))

    (status, data), said = rows(limit, cursor), None
    if data is None:
        said = f"The answer is a file. A program gets it at /{PREFIX}{path} with this token."
        return {"status": status, "next": said}
    if fitting := _rows_that_fit(data):
        # What is left out has to come on the next page, so the same rows are asked for again, but fewer.
        cursor, limit = closer(cursor, fitting)
        status, data = rows(limit, cursor)
        said = f"These rows are long, so there are only {limit} on this page. The cursor leads to the others."
    if isinstance(data, dict) and "results" in data and data.get("next_cursor"):
        data["next_cursor"] = f"{limit}{WITH_LIMIT}{data['next_cursor']}"
    return {"status": status, "next": said, "content": data, "whole": True}


def _asked(names, method, path, query, body=None):
    status, data = names.calls.as_program(method, path, query, body)
    if status >= 400:
        raise refusal(status, data)
    return status, data


def _rows_that_fit(data):
    """How many rows of a page one answer has room for, and at least one. None if it has room for all, or if no other
    page follows that they could go to."""
    if not isinstance(data, dict) or "next_cursor" not in data or size(data) < MOST - ASIDE:
        return None
    sizes = accumulate(size(row) + 1 for row in data["results"])
    room = MOST - ASIDE - size({**data, "results": []})
    fitting = sum(end <= room for end in sizes)
    return max(fitting, 1) if len(data["results"]) > 1 else None


def _path(names, given):
    path = given.strip().translate(DIGITS).removeprefix("/").removeprefix(PREFIX).removesuffix("/")
    if "{" in path or "<" in path:
        raise Stop("The path still has a placeholder.", "Put an ID, a code or a reference where the braces stand.")
    parts = path.split("/")
    for at, (before, part) in enumerate(pairwise(parts), 1):
        code = code_in(part)
        if id := id_in(part):
            parts[at] = id
        elif before == "projects" and part not in _words_after(before):
            parts[at] = names.project(part)["id"]
        elif before == "departments" and part not in _words_after(before):
            parts[at] = str(names.department(part)["id"])
        elif code and before == "work-items":
            # On its own an address takes the code, and in a project it takes the ID.
            alone = at == 1 and len(parts) == 2
            parts[at] = "-".join(code) if alone else str(names.item(part)["id"])
        elif code and before == "requests":
            alone = at + 1 == len(parts)
            parts[at] = "-".join(code) if alone else str(names.get(f"requests/{'-'.join(code)}")["id"])
    return "/".join(parts)


@cache
def _words_after(word):
    """What stands after `word` in an address as it is, such as "overview" in projects/overview."""
    pairs = (pair for row in ROWS_OF_THE_TABLE.values() for pair in pairwise(row.public.split("/")))
    return {after for before, after in pairs if before == word and "<" not in after}
