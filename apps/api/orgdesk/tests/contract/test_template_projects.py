# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F401, F811

"""A Project template makes a new project or list in each row (FR-24.1, FR-24.66, design 11.14)."""

from datetime import UTC, date, datetime

import pytest

from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_MANAGE
from orgdesk.items import second_names
from orgdesk.org import access
from orgdesk.org.models import ProjectPlace
from orgdesk.proj.template_models import MadeFrom
from orgdesk.proj.tpl import runs
from orgdesk.proj.template_models import Template
from orgdesk.tests.contract.test_templates_api import drafted, made, new, org, portal, refusal, saved, shared
from orgdesk.tests.give import give
from plane.db.models import (
    Cycle,
    CycleIssue,
    Estimate,
    EstimatePoint,
    Issue,
    IssueView,
    Label,
    Module,
    ModuleIssue,
    Project,
    ProjectMember,
    State,
)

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


def intranet_to_save(org):
    """Intranet as Omar manages it: the work items of the portal, a state with an Arabic name, a cycle, a module that
    Lina leads, a shared view that filters by a person and by a state, Omar's own view and Sara's, and an estimate."""
    it = portal(org)
    project = org.intranet
    doing = it.top.state
    second_names.put(doing, "قيد العمل")
    sprint = Cycle.objects.create(
        name="Sprint 1",
        project=project,
        owned_by=org.Omar,
        start_date=datetime(2027, 2, 26, tzinfo=UTC),
        end_date=datetime(2027, 3, 11, tzinfo=UTC),
    )
    CycleIssue.objects.create(cycle=sprint, issue=it.design, project=project, workspace=project.workspace)
    phase = Module.objects.create(
        name="Phase 1",
        project=project,
        lead=org.Lina,
        status="in-progress",
        start_date=date(2027, 3, 1),
        target_date=date(2027, 3, 20),
    )
    ModuleIssue.objects.create(module=phase, issue=it.top, project=project, workspace=project.workspace)
    shared_view = {
        "filters": {"priority": ["high"], "assignees": [str(org.Lina.id)]},
        "rich_filters": {"and": [{"priority__in": "high"}, {"state_id__in": str(doing.id)}]},
        "display_filters": {"layout": "list"},
    }
    IssueView.objects.create(
        name="Open", project=project, workspace=project.workspace, access=1, owned_by=org.Sara, **shared_view
    )
    for person, name in ((org.Omar, "Mine"), (org.Sara, "Sara's own")):
        IssueView.objects.create(name=name, project=project, workspace=project.workspace, access=0, owned_by=person)
    size = Estimate.objects.create(name="Size", type="points", project=project)
    points = [
        EstimatePoint.objects.create(estimate=size, key=key, value=v, project=project) for key, v in enumerate("123")
    ]
    it.build.estimate_point = points[1]
    it.build.save()
    Project.objects.filter(id=project.id).update(
        estimate=size, project_lead=org.Lina, cycle_view=True, module_view=True, issue_views_view=True
    )
    return it


def test_a_project_is_saved_with_what_it_holds_and_nobody_by_name(org):
    intranet_to_save(org)
    source = {"kind": "project", "id": str(org.intranet.id)}
    look = saved(org, "Omar", source, preview=True)
    assert look.status_code == 200, look.json()
    assert look.json()["counts"] == {"variables": 0, "items": 4, "links": 2, "cycles": 1, "modules": 1}
    members = ProjectMember.objects.filter(project=org.intranet, is_active=True).exclude(member=org.Omar).count()
    assert members >= 2
    assert {one["what"]: one["count"] for one in look.json()["left_out"]} == {
        "assignees": 3,
        "leads": 2,
        "members": members,
        "mentions": 1,
        "pictures": 1,
        "restricted_values": 1,
        "people_files_relations": 1,
        "view_filters": 2,
    }
    assert Template.objects.count() == 0

    found = saved(org, "Omar", source)
    assert found.status_code == 201, found.json()
    assert (found.json()["kind"], found.json()["name"]["label"]) == ("project", "Intranet")
    payload = found.json()["payload"]
    assert payload["variables"] == []
    project = payload["project"]
    assert {key: project[key] for key in ("name", "kind", "features")} == {
        "name": "Intranet",
        "kind": "project",
        "features": {
            "cycles": True,
            "modules": True,
            "views": True,
            "pages": True,
            "intake": False,
            "time_tracking": False,
        },
    }
    assert "lead" not in project
    # A color that is not of six digits is left out, and the project's states keep their Arabic names.
    assert {"name": "Doing", "name_ar": "قيد العمل", "group": "started"} in project["states"]
    assert project["labels"] == [{"name": "Web", "color": "#336699"}]
    # Sara's private view stays hers; what names a person or a state of this project is cleared.
    assert [view["name"] for view in project["views"]] == ["Open", "Mine"]
    shared_view = project["views"][0]
    assert shared_view["filters"] == {"priority": ["high"], "assignees": None}
    assert shared_view["rich_filters"] == {"and": [{"priority__in": "high"}]}
    assert shared_view["display_filters"] == {"layout": "list"}
    assert project["estimate"] == {"name": "Size", "type": "points", "points": ["1", "2", "3"]}
    # Dates count from the cycle's start, the earliest of all.
    assert payload["cycles"] == [{"n": 1, "name": "Sprint 1", "start": "START", "end": "START + 13"}]
    assert payload["modules"] == [
        {"n": 1, "name": "Phase 1", "start": "START + 3", "due": "START + 22", "status": "in-progress"}
    ]
    top, design, build, outside = payload["items"]
    assert (top["title"], top["start"], top["modules"], "cycle" in top) == (
        "Launch the { {portal}}",
        "START + 3",
        [1],
        False,
    )
    assert (design["parent"], design["cycle"]) == (1, 1)
    assert build["estimate"] == {"value": "2"}
    assert outside["title"] == "Old site" and "parent" not in outside
    assert payload["links"] == [{"from": 2, "to": 3, "type": "FS"}, {"from": 1, "to": 4, "type": "relates_to"}]
    row_ = Template.objects.get(id=found.json()["id"])
    assert (row_.source_kind, row_.source_project_id) == ("project", org.intranet.id)

    # With people as variables, the leads become variables too.
    leads = saved(org, "Omar", source, preview=True, people_as_variables=True).json()["left_out"]
    assert "leads" not in [one["what"] for one in leads] and "assignees" not in [one["what"] for one in leads]


def test_a_saved_project_makes_a_new_one_with_its_estimate(org):
    intranet_to_save(org)
    template = saved(org, "Omar", {"kind": "project", "id": str(org.intranet.id)}, name={"en": "Site project"})
    assert template.status_code == 201, template.json()
    give(org.Omar, "department_manager", {"department": org.it.id})
    found = run_of(
        org,
        template.json(),
        [{"start": "2027-06-01", "project": {"name": "New site", "identifier": "SITE"}}],
        person="Omar",
    )
    assert found.status_code == 201, found.json()
    assert found.json()["instances"][0]["state"] == "done", found.json()
    project = Project.objects.get(identifier="SITE")
    points = list(
        EstimatePoint.objects.filter(estimate=project.estimate).order_by("key").values_list("value", flat=True)
    )
    assert (project.estimate.name, project.estimate.type, points) == ("Size", "points", ["1", "2", "3"])
    build = Issue.issue_objects.get(project=project, name="Build pages")
    assert build.estimate_point.estimate_id == project.estimate_id and build.estimate_point.value == "2"
    assert Module.objects.get(project=project).name == "Phase 1"
    assert Cycle.objects.get(project=project).name == "Sprint 1"
    assert set(IssueView.objects.filter(project=project).values_list("name", flat=True)) == {"Open", "Mine"}


def test_saving_a_project_needs_its_manager_and_no_schedule(org):
    source = {"kind": "project", "id": str(org.intranet.id)}
    assert refusal(saved(org, "Sara", source, preview=True)) == (403, "cannot_save_as_template")
    for person in ("Dana", "Huda", "Zaid"):
        assert refusal(saved(org, person, source)) == (404, "not_found")
    assert refusal(saved(org, "Omar", source, for_schedule=True)) == (422, "invalid_template")
    assert Template.objects.count() == 0
