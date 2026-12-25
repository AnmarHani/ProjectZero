# SPDX-License-Identifier: AGPL-3.0-only

"""The points of a quiz. The right answers leave the server only with a result that its owner lets people see."""

from projectzero.forms import rules
from projectzero.forms.definition import CHOICES


def _is_right(item, value):
    right = item["right"]
    if item["type"] == "choices":
        return sorted(one for one in value if isinstance(one, str)) == sorted(right) and len(value) == len(right)
    if item["type"] in CHOICES:
        return value in right
    if item["type"] == "short_text":
        return value.casefold() in {one.casefold() for one in right}
    return value == right


def result(definition, values):
    """`{"score", "most", "questions": {ID: {"right", "points", "answer"}}}` over the questions this person saw."""
    seen, found = set(rules.shown(definition["items"], values)), {}
    for item in definition["items"]:
        # False is a right answer to a question with yes or no.
        if item["id"] not in seen or item.get("right") in (None, []):
            continue
        value = values.get(item["id"])
        right = rules.given(value) and _is_right(item, value)
        found[item["id"]] = {"right": right, "points": item["points"], "answer": item["right"]}
    return {
        "score": sum(one["points"] for one in found.values() if one["right"]),
        "most": sum(one["points"] for one in found.values()),
        "questions": found,
    }


def score(definition, values):
    """The points, or None for a form that is no quiz."""
    return result(definition, values)["score"] if definition["quiz"] else None
