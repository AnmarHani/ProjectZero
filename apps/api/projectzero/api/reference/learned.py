# SPDX-License-Identifier: AGPL-3.0-only

"""What the tests have seen of each address: `learned.json`, written by `projectzero.tests.learn`.

{"GET projects/{project_id}": {
    "answers": {"200": {"type": "application/json", "schema": …}},    `type` is a list when there are several
    "asked": the query parameters that the view looks for,
    "body": the description of the bodies that were accepted,
    "checked": [[serializer, "body" or "query" or "part", many, partial]],
}}
"""

import json
from functools import cache
from pathlib import Path

from projectzero.api.reference import shapes

FILE = Path(__file__).with_name("learned.json")
JSON = "application/json"


def types_of(answer):
    """The content types of an answer, JSON first."""
    kinds = answer.get("type")
    return kinds if isinstance(kinds, list) else [kinds] if kinds else []


def joined(one, other):
    """What both have seen."""
    if one is None:
        return other
    answers = dict(one["answers"])
    for status, answer in other["answers"].items():
        before = answers.get(status, {})
        kinds = sorted({*types_of(before), *types_of(answer)}, key=lambda kind: (kind != JSON, kind))
        answers[status] = {"type": kinds if len(kinds) > 1 else kinds[0] if kinds else None}
        if schema := shapes.merge(before.get("schema"), answer.get("schema")):
            answers[status]["schema"] = schema
    checked = {tuple(row) for row in [*one["checked"], *other["checked"]]}
    return {
        "answers": dict(sorted(answers.items())),
        "asked": sorted({*one["asked"], *other["asked"]}),
        "body": shapes.merge(one["body"], other["body"]) or None,
        "checked": [list(row) for row in sorted(checked)],
    }


def text_of(everything):
    return json.dumps(everything, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


@cache
def everything():
    return json.loads(FILE.read_text(encoding="utf-8"))
