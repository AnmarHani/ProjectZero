# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Existing tasks are always read under lock. Writes go through the same addresses as manual edits."""

from uuid import UUID

from projectzero.ai.assistant import recheck, refs, sight
from projectzero.org.workspace import the_workspace

EXISTING = {"item.change", "item.comment", "personal.change", "personal.move"}


def prepare(user, action, fields):
    """Check immutable targets, re-read permissions and compare only the fields to be overwritten."""
    kind = action["kind"]
    item = kind.startswith("item.")
    key, source = ("item_id", "item") if item else ("task_id", "personal")
    selected = fields[key]
    if selected != action["fields"].get(key):
        return "invalid", [key], {}
    targets = refs.reread(user, [(source, selected)], lock=True)
    if not targets:
        return "not_found", [], {}
    target = targets[0]
    if item:
        if not sight.can_add(user, target.project_id):
            return "no_right", [], {}
        if wrong := recheck._not_in(user, sight.project(user, target.project_id), fields):
            return "invalid", sorted(wrong), {}
    before = action.get("before", {})
    if kind.endswith(".change"):
        touched = set(fields) - {key}
        if not touched or not touched <= before.keys():
            return "invalid", sorted(touched - before.keys()), {}
    elif kind == "personal.move":
        # A stale move would publish unreviewed private content. "Anyway" cannot authorize that.
        if target.values["done"]:
            return "not_done", [], {}
        if not target.revision or target.revision != action.get("revision"):
            return "move_changed", [], {}
        touched = set()
    else:
        touched = set()
    now = {name: target.values[name] for name in touched if target.values[name] != before.get(name)}
    if item:
        fields["project_id"] = str(target.project_id)
        if "module_ids" in fields:
            fields["_previous_modules"] = target.values["module_ids"]
    return None, [], now


def _base(fields):
    return f"/api/workspaces/{the_workspace().slug}/projects/{fields['project_id']}/"


def change_item(request, fields, done):
    from projectzero.ai.assistant import run

    item, base = fields["item_id"], _base(fields)
    changes = {
        key: value
        for key, value in fields.items()
        if key not in {"item_id", "project_id", "cycle_id", "module_ids", "_previous_modules"}
    }
    if "title" in changes:
        changes["name"] = changes.pop("title")
    if changes:
        run.call(request, "PATCH", f"{base}issues/{item}/", changes)
    if cycle := fields.get("cycle_id"):
        run.call(request, "POST", f"{base}cycles/{cycle}/cycle-issues/", {"issues": [item]})
    if "module_ids" in fields:
        previous, selected = set(fields["_previous_modules"]), set(fields["module_ids"])
        run.call(
            request,
            "POST",
            f"{base}issues/{item}/modules/",
            {"modules": sorted(selected - previous), "removed_modules": sorted(previous - selected)},
        )
    return run.Thing("item", UUID(item), UUID(fields["project_id"]))


def comment(request, fields, done):
    from projectzero.ai.assistant import run

    item = fields["item_id"]
    run.call(
        request, "POST", f"{_base(fields)}issues/{item}/comments/", {"comment_html": run._paragraphs(fields["text"])}
    )
    return run.Thing("item", UUID(item), UUID(fields["project_id"]))


def change_personal(request, fields, done):
    from projectzero.ai.assistant import run

    task = fields["task_id"]
    values = {key: value for key, value in fields.items() if key != "task_id"}
    run.call(request, "PATCH", f"/api/pz/me/personal-tasks/{task}/", values)
    return run.Thing("personal", UUID(task))


def move_personal(request, fields, done):
    from projectzero.ai.assistant import run

    created = run.call(
        request, "POST", f"/api/pz/me/personal-tasks/{fields['task_id']}/move/", {"project_id": fields["project_id"]}
    )
    return run.Thing("item", UUID(str(created["id"])), UUID(fields["project_id"]))
