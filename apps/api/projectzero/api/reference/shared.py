# SPDX-License-Identifier: AGPL-3.0-only

"""Objects that several addresses take or give. They have a name and stand only once in the reference."""

import json
from collections import Counter
from functools import cache

from projectzero.api.reference import operations
from projectzero.api.reference.shapes import types
from projectzero.org.tokens.v1 import PREFIX

# From this many fields on, a form that comes back gets a name and stands only once.
_LONG = 6
# Better names than those of the fields where such a form stands first.
_BETTER = {
    "issue": "work_item",
    "issue_detail": "work_item_detail",
    "issue_related": "related_work_item",
    "blocked_by": "related_work_item",
    "work-items": "work_item_row",
    "pz": "rights",
    "assign": "request_row",
    "set": "status_set",
    "asks": "timer",
    "health": "project_row",
}


def mark_of(schema):
    """The same for two forms that say the same, whether or not they may be null."""
    if len(schema.get("properties", ())) < _LONG or set(types(schema)) - {"null"} != {"object"}:
        return None
    return json.dumps(schema["properties"], sort_keys=True) + json.dumps(sorted(schema.get("required", ())))


def _objects(schema, name):
    """Every object in it, with the name of the field where it stands, or else `name`."""
    for key in ("items", "additionalProperties"):
        if schema.get(key):
            yield from _objects(schema[key], name)
    for field, one in schema.get("properties", {}).items():
        yield from _objects(one, name if field == "results" else field)
    if schema.get("properties"):
        yield schema, name


def _name(words):
    return "".join(_one_of(word).capitalize() for word in words.replace("-", "_").split("_"))


def _one_of(word):
    """`entries` → `entry`, `statuses` → `status`, `cards` → `card`"""
    if word.endswith("ies"):
        return f"{word[:-3]}y"
    if word.endswith("uses"):
        return word[:-2]
    return word if word.endswith(("ss", "us")) else word.removesuffix("s")


@cache
def forms():
    """{mark: name} and {name: schema} of the forms that stand in several addresses. The first place names them."""
    times, first = Counter(), {}
    for operation in operations():
        words = [word for word in operation["path"].removeprefix(f"/{PREFIX}").split("/") if "{" not in word]
        for schema, name in ((operation["body"], f"{words[-1]}-body"), (operation["answer"]["schema"], words[-1])):
            for found, place in _objects(schema or {}, name):
                if mark := mark_of(found):
                    times[mark] += 1
                    first.setdefault(mark, (words[0], place, found))
    names, schemas = {}, {}
    for mark, count in times.items():
        if count < 2:
            continue
        area, place, schema = first[mark]
        name = _name(_BETTER.get(place, place))
        # The second comment is that of a request, say.
        if name in schemas and _name(area) not in name:
            name = f"{_name(area)}{name}"
        base, number = name, 2
        while name in schemas:
            name, number = f"{base}{number}", number + 1
        names[mark], schemas[name] = name, {**schema, "type": "object"}
    return names, schemas
