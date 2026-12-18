# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F401, F811

"""A Project template makes a new project or list in each row (FR-24.1, FR-24.66, design 11.14)."""

import pytest

from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_MANAGE
from orgdesk.items import second_names
from orgdesk.org import access
from orgdesk.org.models import ProjectPlace
from orgdesk.proj.template_models import MadeFrom
from orgdesk.proj.tpl import runs
from orgdesk.tests.contract.test_templates_api import drafted, made, new, org, refusal, shared
from plane.db.models import Cycle, CycleIssue, Issue, IssueView, Label, Module, ModuleIssue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-24.1")]


def office_move(org, *, person="Huda", change=None):
    """A Project template of Huda's: the new project's states, labels and a view, one cycle and one module, and two
    work items, one for the owner, who leads the project, and one for a helper."""
    template = made(org, person, new("project", "Office move"))
    draft = template["draft"] | {
        "variables": [
            {"key": "owner", "type": "person", "name": {"en": "Owner"}, "required": True},
            {"key": "helper", "type": "person", "name": {"en": "Helper"}},
        ],
        "project": {
            "name": "Move {{owner}}",
            "lead": {"var": "owner"},
            "features": {"cycles": True, "modules": True, "views": True},
            "states": [
                {"name": "To do", "name_ar": "للعمل", "group": "unstarted", "default": True},
                {"name": "Doing", "group": "started"},
                {"name": "Done", "group": "completed"},
            ],
            "labels": [{"name": "Move", "color": "#ff0000"}],
            "views": [{"name": "Mine", "filters": {}}],
        },
        "cycles": [{"n": 1, "name": "Week one", "start": "START", "end": "START + 6"}],
        "modules": [{"n": 1, "name": "Packing"}],
        "items": [
            {
                "n": 1,
                "title": "Pack",
                "state": {"name": "Doing"},
                "labels": [{"name": "Move"}],
                "assignees": [{"var": "owner"}],
                "start": "START",
                "due": "START + 2 weeks",
                "cycle": 1,
                "modules": [1],
            },
            {
                "n": 2,
                "parent": 1,
                "title": "Label boxes",
                "labels": [{"name": "Boxes"}],
                "assignees": [{"var": "helper"}],
            },
        ],
    }
    if change:
        change(draft)
    template = drafted(org, person, template, draft)
    assert org.call[person]("POST", f"templates/{template['id']}/publish/").status_code == 201
    return template


def row(org, code="MOVE", **more):
    values = {"owner": str(org.Omar.id), "helper": str(org.Sara.id)}
    return {"start": "2027-03-01", "values": values, "project": {"identifier": code}} | more


def run_of(org, template, rows, *, person="Huda", key="first", where=None):
    body = {"target": where or {"folder": str(org.support.id)}, "rows": rows}
    return org.call[person]("POST", f"templates/{template['id']}/runs/", body, **{"Idempotency-Key": key})


def test_a_project_template_makes_its_project_with_everything_in_it(org):
    template = office_move(org)
    found = run_of(org, template, [row(org)])
    assert found.status_code == 201, found.json()
    [instance] = found.json()["instances"]
    assert instance["state"] == "done", instance
    project = Project.objects.get(identifier="MOVE")
    assert instance["root"] == {
        "kind": "project",
        "id": str(project.id),
        "ref": "MOVE",
        "name": "Move Omar",
        "project_id": str(project.id),
    }
    # In the folder that was chosen, with what the template switches on, led by the owner.
    place = ProjectPlace.objects.get(project=project)
    assert (place.department_id, place.folder_id, place.kind) == (org.it.id, org.support.id, "project")
    assert (project.cycle_view, project.module_view, project.issue_views_view, project.network) == (True, True, True, 0)
    assert project.project_lead_id == org.Omar.id
    states = {state.name: state for state in State.all_state_objects.filter(project=project)}
    assert set(states) == {"To do", "Doing", "Done", "Triage"} and states["To do"].default
    assert second_names.read("state", [states["To do"].id]) == {states["To do"].id: "للعمل"}
    # Huda made it and Omar leads it, so both manage it; the helper works in it.
    here = {PROJECT: project.id}
    assert access.can(org.Huda.id, PROJECT_MANAGE, here) and access.can(org.Omar.id, PROJECT_MANAGE, here)
    assert access.can(org.Sara.id, PROJECT_ITEMS_WRITE, here) and not access.can(org.Sara.id, PROJECT_MANAGE, here)
    # Its work, matched to what was just made.
    pack, boxes = (Issue.issue_objects.get(project=project, name=name) for name in ("Pack", "Label boxes"))
    assert (pack.state_id, str(pack.start_date), str(pack.target_date)) == (
        states["Doing"].id,
        "2027-03-01",
        "2027-03-15",
    )
    assert list(pack.assignees.values_list("id", flat=True)) == [org.Omar.id]
    assert list(boxes.assignees.values_list("id", flat=True)) == [org.Sara.id]
    assert boxes.parent_id == pack.id and boxes.state_id == states["To do"].id
    assert set(Label.objects.filter(project=project).values_list("name", flat=True)) == {"Move", "Boxes"}
    assert list(pack.labels.values_list("name", flat=True)) == ["Move"]
    cycle, module = Cycle.objects.get(project=project), Module.objects.get(project=project)
    assert cycle.name == "Week one" and CycleIssue.objects.filter(cycle=cycle, issue=pack).exists()
    assert module.name == "Packing" and ModuleIssue.objects.filter(module=module, issue=pack).exists()
    view = IssueView.objects.get(project=project)
    assert (view.name, view.access, view.owned_by_id) == ("Mine", 0, org.Huda.id)
    # What it was made from: the project at the top.
    assert MadeFrom.objects.get(project=project).top is True
    assert MadeFrom.objects.get(issue=pack).top is False
    assert AuditEntry.objects.filter(action="project.created", project_id=project.id, actor_id=org.Huda.id).exists()
    # The same key again is the same run.
    again = run_of(org, template, [row(org, "OTHER")])
    assert again.json()["id"] == found.json()["id"] and not Project.objects.filter(identifier="OTHER").exists()


def test_a_list_leaves_out_cycles_and_modules(org):
    template = office_move(org)
    where = {"department": str(org.it.id), "kind": "list"}
    body = {"target": where, "rows": [row(org)], "detail": 0}
    preview = org.call["Huda"]("POST", f"templates/{template['id']}/preview/", body)
    assert preview.status_code == 200, preview.json()
    plan = preview.json()["plan"]
    assert plan["ok"] and plan["project"]["kind"] == "list" and plan["cycles"] == plan["modules"] == []
    assert {(one["at"], one["what"]) for one in plan["left_out"]} >= {("cycle:1", "Week one"), ("module:1", "Packing")}
    found = run_of(org, template, [row(org)], where=where)
    assert found.json()["instances"][0]["state"] == "done", found.json()["instances"]
    project = Project.objects.get(identifier="MOVE")
    assert ProjectPlace.objects.get(project=project).kind == "list"
    assert (project.cycle_view, project.module_view) == (False, False)
    assert not Cycle.objects.filter(project=project).exists() and not Module.objects.filter(project=project).exists()
    assert Issue.issue_objects.filter(project=project).count() == 2


def test_every_row_needs_its_own_free_name_and_code(org):
    template = office_move(org)
    rows = [row(org), row(org, "move", values={"owner": str(org.Omar.id)}), row(org, "INTRA")]
    found = run_of(org, template, rows)
    assert refusal(found) == (422, "rows_have_problems")
    problems = {one["position"]: [p["code"] for p in one["problems"]] for one in found.json()["details"]["rows"]}
    # The second row is named after Omar too; the third has the code of Intranet.
    assert problems == {1: ["name_taken", "code_taken"], 2: ["code_taken", "name_taken"]}
    assert not Project.objects.filter(identifier="MOVE").exists()


def test_only_who_may_add_a_project_there_makes_one(org):
    template = office_move(org)
    assert shared(org, "Huda", template, [{"kind": "person", "id": str(org.Sara.id)}]).status_code == 200
    assert refusal(run_of(org, template, [row(org)], person="Sara")) == (403, "cannot_create_here")
    assert not Project.objects.filter(identifier="MOVE").exists()


def test_a_row_that_fails_leaves_no_project_and_can_be_made_again(org):
    template = office_move(org)
    found = run_of(org, template, [row(org), row(org, "MOVE2", values={"owner": str(org.Lina.id)})])
    assert found.status_code == 202, found.json()
    # Meanwhile somebody takes the first row's code.
    Project.objects.create(name="Other", identifier="MOVE", workspace=org.intranet.workspace, network=0)
    assert runs.execute(found.json()["id"]) is True
    shown = org.call["Huda"]("GET", f"template-runs/{found.json()['id']}/").json()
    first, second = shown["instances"]
    assert (first["state"], first["error"]["code"]) == ("failed", "code_taken")
    assert second["state"] == "done" and second["root"]["name"] == "Move Lina"
    assert Project.objects.filter(name="Move Omar").count() == 0
    retried = org.call["Huda"](
        "POST",
        f"template-runs/{found.json()['id']}/retry/",
        {"rows": [{"position": 0, "values": row(org)["values"], "project": {"identifier": "MOVE1"}}]},
    )
    assert retried.status_code == 200, retried.json()
    assert retried.json()["instances"][0]["state"] == "done"
    assert Project.objects.get(identifier="MOVE1").name == "Move Omar"


def test_taking_the_run_back_deletes_the_new_projects_nobody_changed(org):
    template = office_move(org)
    found = run_of(org, template, [row(org), row(org, "MOVE2", values={"owner": str(org.Lina.id)})])
    run_id = found.json()["id"]
    assert runs.execute(run_id) is True
    kept = Project.objects.get(identifier="MOVE2")
    # Lina adds a work item of her own to the second project.
    Issue.objects.create(name="Mine", project=kept, workspace=kept.workspace, created_by=org.Lina)
    taken = org.call["Huda"]("POST", f"template-runs/{run_id}/undo/")
    assert taken.status_code == 200, taken.json()
    first, second = taken.json()["instances"]
    assert (first["state"], second["state"]) == ("undone", "kept")
    assert not Project.objects.filter(identifier="MOVE").exists()
    assert Project.objects.filter(identifier="MOVE2").exists()
    assert not MadeFrom.objects.filter(project__identifier="MOVE").exists()
