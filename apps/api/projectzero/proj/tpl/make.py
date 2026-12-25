# SPDX-License-Identifier: AGPL-3.0-only

"""Writing what one row of a run made: the plan of `planner`, in an existing project or list (the table
of writers). Everything is written through what Plane's own windows use, inside the caller's transaction and as the
person who uses the template, whom `crum` has.

`write(plan, target, trace=...)` gives `(made, root, issues)`: the IDs it wrote, the thing at the top and the work items
with what was sent for each, for Plane's history once the transaction is committed.
"""

from datetime import datetime, time
from uuid import UUID

from django.utils import timezone

from projectzero.items import effort, item_values, labels as shared_labels, plane_create, team_work
from projectzero.proj.template_models import MadeFrom
from plane.app.serializers import CycleWriteSerializer, ModuleWriteSerializer
from plane.db.models import CycleIssue, IssueRelation, Label, ModuleIssue

# A link of the template as Plane's relation: (type, whether the "to" end holds the row). Plane has no start-to-finish
# type, so it is a plain relation until dependencies keep the real type and the delay.
RELATIONS = {
    "FS": ("blocked_by", True),
    "SS": ("start_before", False),
    "FF": ("finish_before", False),
    "SF": ("relates_to", False),
    "relates_to": ("relates_to", False),
}


class NotWritten(Exception):
    """Plane refused one thing. `at` says which, as a problem of the plan does."""

    def __init__(self, at, code="not_written", details=None):
        super().__init__(code)
        self.at, self.code, self.details = at, code, details or {}


def write(plan, target, *, trace, new_project=False):
    """With `new_project`, the project itself is what the row made at its top."""
    project = target.project
    made = {"cycles": [], "modules": [], "issues": [], "relations": [], "labels": []}
    labels = _labels(plan, project, made)
    cycles = {cycle["n"]: _cycle(cycle, project, target.person, made) for cycle in plan.cycles}
    modules = {module["n"]: _module(module, project, made) for module in plan.modules}
    items, issues = {}, []
    for item in _parents_first(plan.items):
        written = _written(item, items, labels)
        try:
            issue = plane_create.create_item(project, written)
        except plane_create.NotMade as refused:
            raise NotWritten(f"item:{item['n']}", details={"plane": refused.errors}) from None
        items[item["n"]] = issue
        made["issues"].append(str(issue.id))
        issues.append((issue, written))
        if team := item.get("team"):
            team_work.set_team(target.person, issue, UUID(team["id"]), {"project": project.id})
        if item.get("effort"):
            effort.put(target.person, issue, item["effort"], history=False)
        if item["fields"]:
            item_values.write(target.person, issue.id, item["fields"])
        if item.get("cycle") in cycles:
            CycleIssue.objects.create(cycle=cycles[item["cycle"]], issue=issue, project=project)
        for n in item.get("modules") or []:
            if n in modules:
                ModuleIssue.objects.create(module=modules[n], issue=issue, project=project)
    for link in plan.links:
        kind, reversed_ = RELATIONS[link["type"]]
        one, other = items[link["from"]], items[link["to"]]
        if reversed_:
            one, other = other, one
        relation = IssueRelation.objects.create(issue=one, related_issue=other, relation_type=kind, project=project)
        made["relations"].append(str(relation.id))
    root = {"kind": "project", "id": project.id} if new_project else _root(plan, items, cycles)
    _trace(items, cycles, root, trace | {"made_by": target.person}, project if new_project else None)
    return made, root, issues


def _labels(plan, project, made):
    """The labels to use by name: those of the project, and those made now where the person may and asked to."""
    found = {}
    for item in plan.items:
        for label in item["labels"]:
            key = label["name"].strip().lower()
            if key in found:
                continue
            if label["create"]:
                # Project creation has already copied labels from the organization and department.
                shared = shared_labels.matching_copy(project, key)
                if shared:
                    found[key] = shared.id
                    continue
                new = Label.objects.create(project=project, name=label["name"].strip(), color=label.get("color") or "")
                made["labels"].append(str(new.id))
                found[key] = new.id
            else:
                found[key] = label["id"]
    return found


def _cycle(cycle, project, person, made):
    data = {"name": cycle["name"], "description": cycle["description"] or ""}
    if cycle["start"] and cycle["end"]:
        data |= {"start_date": _moment(cycle["start"]), "end_date": _moment(cycle["end"])}
    body = CycleWriteSerializer(data=data, context={"project_id": project.id})
    if not body.is_valid():
        raise NotWritten(f"cycle:{cycle['n']}", details={"plane": body.errors})
    saved = body.save(project_id=project.id, owned_by=person)
    made["cycles"].append(str(saved.id))
    return saved


def _module(module, project, made):
    data = {"name": module["name"], "description": module["description"] or "", "status": module["status"]}
    if module["start"]:
        data["start_date"] = module["start"].isoformat()
    if module["due"]:
        data["target_date"] = module["due"].isoformat()
    if module.get("lead"):
        data["lead_id"] = module["lead"]
    body = ModuleWriteSerializer(data=data, context={"project": project})
    if not body.is_valid():
        raise NotWritten(f"module:{module['n']}", details={"plane": body.errors})
    saved = body.save()
    made["modules"].append(str(saved.id))
    return saved


def _written(item, items, labels):
    """What Plane's window would send for this work item."""
    written = {
        "name": item["title"],
        "description_html": item["description_html"] or "<p></p>",
        "priority": item["priority"],
        "assignee_ids": [person["id"] for person in item["assignees"]],
        "label_ids": [str(labels[label["name"].strip().lower()]) for label in item["labels"]],
    }
    if item["start"]:
        written["start_date"] = item["start"].isoformat()
    if item["due"]:
        written["target_date"] = item["due"].isoformat()
    if item["state"]:
        written["state_id"] = item["state"]["id"]
    if item["parent"] is not None:
        written["parent_id"] = str(items[item["parent"]].id)
    if item["estimate"]:
        written["estimate_point"] = item["estimate"]["id"]
    if item["type"]:
        written["type"] = item["type"]["id"]
    return written


def _parents_first(items):
    parents = {item["n"]: item["parent"] for item in items}

    def depth(n):
        seen = 0
        while parents.get(n) is not None and seen <= len(parents):
            n, seen = parents[n], seen + 1
        return seen

    return sorted(items, key=lambda item: depth(item["n"]))


def _root(plan, items, cycles):
    if cycles:
        cycle = next(iter(cycles.values()))
        return {"kind": "cycle", "id": cycle.id}
    top = next((item for item in plan.items if item["parent"] is None), None)
    return {"kind": "work_item", "id": items[top["n"]].id} if top else {"kind": "", "id": None}


def _trace(items, cycles, root, common, project=None):
    """What each thing was made from: `common` names the template, its version and who made it."""
    rows = [MadeFrom(issue=issue, top=issue.id == root["id"], **common) for issue in items.values()]
    rows += [MadeFrom(cycle=cycle, top=cycle.id == root["id"], **common) for cycle in cycles.values()]
    if project is not None:
        rows.append(MadeFrom(project=project, top=True, **common))
    MadeFrom.objects.bulk_create(rows)


def _moment(day):
    return datetime.combine(day, time.min, tzinfo=timezone.get_current_timezone()).isoformat()
