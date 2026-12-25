# SPDX-License-Identifier: AGPL-3.0-only

"""Checks the fields of an action again at Confirm, with what the person corrected, as if they were new.

The browser checks nothing that matters. Plane's view would
quietly drop a person or a label of another project, so each value is checked here against what the person sees.
"""

import uuid
from datetime import date

from projectzero.ai import prompts
from projectzero.ai.assistant import actions, plan, sight

PRIORITIES = {*prompts.PRIORITIES, "none"}
TEXTS = {"title": plan.TITLE_LENGTH, "description": plan.NOTES_LENGTH, "notes": plan.NOTES_LENGTH}
DATES = ("start_date", "target_date", "due_on")


def check(user, kind, fields):
    """`(code, names)`: `(None, [])` when every value is good, else a code of a `Result` and the fields it is about."""
    known = actions.KINDS[kind]
    wrong = invalid_values(fields, known)
    wrong |= {name for name, is_needed in known.items() if is_needed and fields.get(name) in (None, "", [])}
    if wrong:
        return "invalid", sorted(wrong)
    if fields.get("start_date") and fields.get("target_date") and fields["start_date"] > fields["target_date"]:
        return "invalid", ["start_date", "target_date"]
    if "project_id" not in fields:
        return None, []
    project_id = uuid.UUID(fields["project_id"])
    project = sight.project(user, project_id)
    if not project:
        return "not_found", ["project_id"]
    if not sight.can_add(user, project_id):
        return "no_right", ["project_id"]
    wrong = _not_in(user, project, fields)
    return ("invalid", sorted(wrong)) if wrong else (None, [])


def invalid_values(fields, known):
    """A correction can clear a known optional field. The merged action checks required values."""
    return {
        name for name, value in fields.items() if name not in known or (value is not None and not _fits(name, value))
    }


def _fits(name, value):
    """Whether the value has the right shape. What it names is checked against the project afterwards."""
    if name == "text":
        return isinstance(value, str) and bool(value.strip()) and len(value) <= 2000
    if name == "parent":
        return _is_id(value)
    if name == "comment":
        return isinstance(value, str) and len(value) <= 10_000
    if name in TEXTS:
        return isinstance(value, str) and (name != "title" or value.strip()) and len(value) <= TEXTS[name]
    if name == "priority":
        return isinstance(value, str) and value in PRIORITIES
    if name in DATES:
        return isinstance(value, str) and _is_day(value)
    if name == "done":
        return isinstance(value, bool)
    if name.endswith("_ids"):
        return isinstance(value, list) and all(map(_is_id, value)) and len(value) == len(set(value))
    if name.endswith("_id"):
        return _is_id(value)
    return False


def _is_day(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _is_id(value):
    try:
        return isinstance(value, str) and bool(uuid.UUID(value))
    except ValueError:
        return False


def _not_in(user, project, fields):
    """The fields that name something the project does not have, or that the person cannot see there."""
    has = {
        "state_id": {str(state["id"]) for state in project.states},
        "label_ids": {str(label["id"]) for label in project.labels},
        "assignee_ids": {str(member["id"]) for member in project.members},
    }
    wrong = {name for name, ids in has.items() if not set(_listed(fields.get(name))) <= ids}
    if fields.get("parent") and not sight.parent_allowed(user, project.id, fields["parent"], fields.get("item_id")):
        wrong.add("parent")
    if cycle := fields.get("cycle_id"):
        if not sight.has_cycle(user, project.id, cycle):
            wrong.add("cycle_id")
    if modules := fields.get("module_ids"):
        if not sight.has_modules(user, project.id, modules):
            wrong.add("module_ids")
    return wrong


def _listed(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]
