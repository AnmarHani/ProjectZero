# SPDX-License-Identifier: AGPL-3.0-only

"""The closed list of what the assistant may propose. What is not here cannot be proposed, signed or run."""

KINDS = {}


def register(kind, fields):
    """`fields` is {name: whether it needs a value}. They are those of the address that runs the action."""
    if kind in KINDS:
        raise ValueError(f"{kind!r} is registered already")
    KINDS[kind] = fields


def make(kind, fields, **more):
    """An action as the browser gets it, only without its number and signature: `docs/design.md` 11.13, "Addresses"."""
    known = KINDS[kind]
    if unknown := fields.keys() - known.keys():
        raise ValueError(f"{kind} has no {sorted(unknown)}")
    return {
        "kind": kind,
        "checked": True,
        "can_run": True,
        "why_not": None,
        "fields": fields,
        "thing": None,
        "before": {},
        "from": None,
        "readers": None,
        "marks": [],
        "needs": [name for name, is_needed in known.items() if is_needed and fields.get(name) is None],
        "after": [],
        **more,
    }


register(
    "item.create",
    {
        "project_id": True,
        "title": True,
        "description": False,
        "state_id": False,
        "priority": False,
        "start_date": False,
        "target_date": False,
        "assignee_ids": False,
        "label_ids": False,
        "cycle_id": False,
        "module_ids": False,
    },
)
register("personal.create", {"title": True, "notes": False, "due_on": False, "priority": False, "done": False})
