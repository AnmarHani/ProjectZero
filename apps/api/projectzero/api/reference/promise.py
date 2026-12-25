# SPDX-License-Identifier: AGPL-3.0-only

"""What was published stays: programs that people have built must go on working after an update.

`published.json` holds, for each address, what a program may count on. `broken` compares it with what the code says
now. Something new is always fine, and `manage.py pz_api_reference --publish` adds it to the promise with a release.
"""

import json
from pathlib import Path

from projectzero.api.reference import operations

FILE = Path(__file__).with_name("published.json")


def _paths(schema, at=""):
    schema = schema or {}
    for name, one in schema.get("properties", {}).items():
        yield f"{at}{name}"
        yield from _paths(one, f"{at}{name}.")
    for inner in (schema.get("items"), schema.get("additionalProperties")):
        if isinstance(inner, dict):
            yield from _paths(inner, at)


def now():
    return {
        f"{one['method']} {one['path']}": {
            "areas": sorted(one["areas"]),
            "limited": one["limited"],
            "takes": sorted({*(row["name"] for row in one["parameters"]), *_paths(one["body"])}),
            "needs": sorted((one["body"] or {}).get("required", [])),
            "gives": sorted(set(_paths(one["answer"]["schema"]))),
        }
        for one in operations()
    }


def published():
    return json.loads(FILE.read_text(encoding="utf-8"))


def text_of(promise):
    """One line for each address, so that a change is easy to read."""
    lines = [f"{json.dumps(key)}: {json.dumps(promise[key])}" for key in sorted(promise)]
    return "{\n" + ",\n".join(lines) + "\n}\n"


def broken(before, after):
    """What a program could count on and cannot any more, one line each."""
    for key, was in sorted(before.items()):
        is_now = after.get(key)
        if is_now is None:
            yield f"{key}: gone"
            continue
        for name, word in (("takes", "no longer takes"), ("gives", "no longer answers with")):
            yield from (f"{key}: {word} {field}" for field in was[name] if field not in is_now[name])
        for name in ("areas", "needs"):
            yield from (f"{key}: also needs {one}" for one in is_now[name] if one not in was[name])
        if was["limited"] and not is_now["limited"]:
            yield f"{key}: closed to limited tokens"
