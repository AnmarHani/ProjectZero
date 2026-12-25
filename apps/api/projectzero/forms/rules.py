# SPDX-License-Identifier: AGPL-3.0-only

"""Which questions a person sees. The page applies the same rules while somebody answers (`forms/rules.ts` in the web
app), and `tests/form_rules.json` holds cases that both are tested with. What counts is what is worked out here."""

from projectzero.forms.definition import CHOICES, OTHER, SECTION


def given(value):
    """Whether this is an answer at all. False and 0 are."""
    return value is not None and value != "" and value != [] and value != {}


def shown(items, values):
    """The IDs of the sections and questions that these answers lead to, in order. An answer to a question that is
    itself hidden counts for nothing."""
    found, seen, section_is_shown = [], {}, True
    for item in items:
        fits = holds(item["show_if"], seen)
        if item["type"] == SECTION:
            section_is_shown = fits
        if not (fits and section_is_shown):
            continue
        found.append(item["id"])
        if given(values.get(item["id"])):
            seen[item["id"]] = (item["type"], values[item["id"]])
        if item.get("end_if") and holds(item["end_if"], seen):
            break
    return found


def holds(rule, seen):
    if not rule:
        return True
    results = (_holds(condition, seen.get(condition["question"])) for condition in rule["conditions"])
    return all(results) if rule["match"] == "all" else any(results)


def _holds(condition, answer):
    op, wanted = condition["op"], condition["value"]
    if op in ("empty", "answered"):
        return (answer is None) == (op == "empty")
    if op == "is_not":
        return not _holds({**condition, "op": "is"}, answer)
    if answer is None or wanted is None:
        return False
    kind, value = answer
    if kind in CHOICES:
        chosen = value if isinstance(value, list) else [value]
        return any((OTHER if isinstance(one, dict) else one) in wanted for one in chosen)
    if isinstance(value, str):
        value, wanted = value.strip().casefold(), str(wanted).strip().casefold()
    if op == "is":
        return value == wanted
    if op == "contains":
        return wanted in value
    return value >= wanted if op == "at_least" else value <= wanted
