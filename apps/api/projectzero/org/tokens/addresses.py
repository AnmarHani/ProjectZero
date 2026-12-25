# SPDX-License-Identifier: AGPL-3.0-only

"""From an address for programs to the one inside, before Django looks it up, and back for the links in an answer.

So the gate, the access rules and every view stay as they are. This only finds the way: what a token may do there is
asked again in the gate, by the pattern that Django matched.
"""

import re
from collections import defaultdict
from functools import lru_cache

from django.urls import Resolver404, resolve
from django.urls.resolvers import RoutePattern

from projectzero.org.tokens.v1 import PREFIX, ROWS

_PARAMETER = re.compile(r"<(?:(\w+):)?(\w+)>")
_RANK = {"uuid": 1, "int": 1}


def _rank(part):
    """Fixed words come before IDs, and those before anything else, as nobody means `detailed` as an ID."""
    if "<" not in part:
        return 0
    one = _PARAMETER.fullmatch(part)
    return _RANK.get(one[1], 2) if one else 2


def _shape(public):
    return _PARAMETER.sub(lambda found: f"<{found[1] or 'str'}>", public)


def _compiled():
    shapes = defaultdict(list)
    for row in ROWS.values():
        shapes[_shape(row.public)].append((row, RoutePattern(row.public, is_endpoint=True)))
    by_length = defaultdict(list)
    for shape, rows in shapes.items():
        parts = shape.split("/")
        by_length[len(parts)].append(([_rank(part) for part in parts], shape, rows))
    return {
        length: [rows for *_, rows in sorted(some, key=lambda each: each[:2])] for length, some in by_length.items()
    }


_BY_LENGTH = _compiled()


def _inside(route, pattern, values, slug):
    def fill(found):
        name = found[2]
        return slug if name == "slug" else pattern.converters[name].to_url(values[name])

    return "/" + _PARAMETER.sub(fill, route)


def find(path, slug):
    """{method: the path inside} for a public path, empty for one that does not exist. One slash at the end may stand
    there or not."""
    rest = path.removeprefix("/" + PREFIX).removesuffix("/")
    for rows in _BY_LENGTH.get(rest.count("/") + 1, ()):
        if rows[0][1].match(rest):
            return {row.method: _inside(row.route, pattern, pattern.match(rest)[2], slug) for row, pattern in rows}
    return {}


@lru_cache(maxsize=4096)
def outside(path):
    """The path for programs that reads what a path inside does, or the path itself when there is none."""
    try:
        match = resolve(path)
    except Resolver404:
        return path
    row = ROWS.get((match.route, "GET"))
    if row is None:
        return path
    return f"/{PREFIX}" + _PARAMETER.sub(lambda found: str(match.kwargs[found[2]]), row.public)


def is_ambiguous(request):
    """Whether the path was sent with a slash in another writing. What stands before this server may have read it as
    another address than Django does."""
    raw = getattr(request, "scope", {}).get("raw_path") or request.META.get("RAW_URI", "")
    text = (raw.decode("latin-1") if isinstance(raw, bytes) else raw).split("?")[0].lower()
    return "%2f" in text or "%5c" in text
