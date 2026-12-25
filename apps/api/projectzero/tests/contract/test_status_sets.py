# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


import json
from importlib import import_module
from time import perf_counter
from types import SimpleNamespace

import pytest
from django.apps import apps
from django.db import transaction

from projectzero.items import second_names, status_sets as sets
from projectzero.items.status_models import ProjectStatusSet, StateLink
from projectzero.org import changes, departments
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, IssueActivity, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("statuses")]
BASE = "status-sets/"


@pytest.fixture
def board(workspace, make_user):
    admin = workspace.owner
    manager = make_user("manager@status.example.org")
    reader = make_user("reader@status.example.org")
    plain = make_user("plain@status.example.org")
    give(admin, "admin", ORG)
    projects = []
    for code in ["SITE", "HIDDEN"]:
        project = Project.objects.create(name=code, identifier=code, workspace=workspace, network=0)
        sets.initialize(admin, project, None)
        projects.append(project)
    project = projects[0]
    place = {"project": project.pk}
    give(manager, "maintainer", place)
    give(reader, "reader", place)
    give(admin, "manager", place)
    return SimpleNamespace(
        project=project,
        other=projects[1],
        admin=admin,
        manager=manager,
        reader=reader,
        plain=plain,
        standard=sets.standard(),
        path=f"projects/{project.id}/status-set/",
    )


def new(board):
    made = caller(board.admin)(
        "POST", BASE, {"place": ORG, "name": {"en": "Editorial"}, "copy_of": str(board.standard.id)}
    )
    assert made.status_code == 201, made.content
    return made.json()


@pytest.mark.feature("statuses")
@pytest.mark.feature("statuses")
def test_rights_propagation_order_and_private_usage(board):
    call = caller(board.admin)
    path = f"{BASE}{board.standard.id}/"
    assert refusal(caller(board.manager)("PATCH", path, {"name": {"en": "X"}})) == (403, "forbidden")
    assert caller(board.plain)("GET", board.path).status_code == 404
    assert caller(board.reader)("GET", board.path).json()["can"] == []
    assert caller(board.reader)("GET", board.path + "preview/?set=" + str(board.standard.id)).status_code == 403
    assert caller(board.manager)("GET", board.path).json()["can"] == ["use_another"]
    response = call(
        "POST", path + "statuses/", {"name": {"en": "Check", "ar": "تحقق"}, "color": "#000", "group": "blocked"}
    )
    assert response.status_code == 201, response.content
    statuses = response.json()["statuses"]
    check = statuses[-1]
    assert check["name"]["ar"] == "تحقق" and check["group"] == "blocked"
    copies = State.objects.filter(name="Check")
    assert copies.count() == 2 and all(s.group == "started" for s in copies)
    changed = call("PATCH", path + "statuses/" + check["id"] + "/", {"name": {"en": "Review"}, "default": True})
    assert changed.status_code == 200, changed.content
    assert State.objects.filter(default=True, name="Review").count() == 2
    assert State.objects.filter(default=True).count() == 2
    order = [s["id"] for s in reversed(statuses)]
    assert call("PUT", path + "order/", {"statuses": order}).status_code == 200
    assert State.objects.filter(project=board.other).first().name == "Review"
    response = call("DELETE", path)
    assert refusal(response) == (409, "set_in_use")
    assert response.json()["details"] == {"projects": [{"id": str(board.project.id), "label": "SITE"}], "others": 1}


@pytest.mark.feature("statuses")
def test_in_use_and_history(board):
    call = caller(board.admin)
    path = f"{BASE}{board.standard.id}/statuses/"
    for required in ["unstarted", "completed"]:
        row = board.standard.statuses.get(group=required)
        assert refusal(call("DELETE", path + str(row.id) + "/")) == (422, "set_needs_todo_and_done")
    old = board.standard.statuses.get(group="blocked")
    target = board.standard.statuses.get(group="completed")
    for link in old.copies.select_related("state"):
        Issue.objects.create(name="Blocked work", project=link.state.project, state=link.state)
    path += str(old.id) + "/"
    response = call("DELETE", path)
    assert refusal(response) == (409, "status_in_use") and response.json()["details"]["items"] == 2
    assert call("DELETE", path + f"?move_to={target.id}").status_code == 204
    assert Issue.objects.filter(state__group="completed", completed_at__isnull=False).count() == 2
    assert (
        IssueActivity.objects.filter(actor=board.admin, field="state", old_value="Blocked", new_value="Done").count()
        == 2
    )


@pytest.mark.feature("statuses")
def test_preview_and_switch(board):
    made = new(board)
    blocked = next(s for s in made["statuses"] if s["group"] == "blocked")
    assert caller(board.admin)("DELETE", f"{BASE}{made['id']}/statuses/{blocked['id']}/").status_code == 204
    call = caller(board.manager)
    url = board.path + "preview/?set=" + made["id"]
    preview = call("GET", url).json()
    assert next(row for row in preview["map"] if row["from"]["group"] == "blocked")["to"] is None
    state = State.objects.get(project=board.project, name="Blocked")
    item = Issue.objects.create(name="Waiting", project=board.project, state=state)
    body = {"set": made["id"], "token": preview["token"], "map": {}}
    assert refusal(call("PUT", board.path, body)) == (409, "preview_changed")
    preview = call("GET", url).json()
    body["token"] = preview["token"]
    assert refusal(call("PUT", board.path, body)) == (422, "missing_mapping")
    todo = next(s for s in made["statuses"] if s["group"] == "unstarted")
    body["map"] = {row["from"]["id"]: (row["to"] or todo)["id"] for row in preview["map"]}
    changed = call("PUT", board.path, body)
    assert changed.status_code == 200, changed.content
    item.refresh_from_db()
    assert item.state.name == "Todo"
    assert IssueActivity.objects.get(issue=item, field="state").old_value == "Blocked"
    assert State.objects.filter(project=board.other, name="Blocked").exists()


@pytest.mark.feature("statuses")
def test_department_standard_and_nearest_first(board):
    with changes.change(board.admin) as ch:
        department = departments.create(ch, code="IT", name_en="IT")
    place = {"department": str(department.id)}
    give(board.manager, "maintainer", place)
    call = caller(board.manager)
    data = {"place": place, "name": {"en": "IT"}, "is_standard": True}
    assert caller(board.plain)("POST", BASE, data).status_code == 404
    made = call("POST", BASE, data)
    assert made.status_code == 201, made.content
    answer = call("GET", BASE + "?place=" + json.dumps(place))
    assert [s["scope"]["kind"] for s in answer.json()] == ["department", "organization"]
    assert str(sets.standard(department.pk).id) == made.json()["id"]


@pytest.mark.feature("statuses")
def test_migration_preserves_each_state_and_skips_queues(workspace):
    project = Project.objects.create(name="Legacy", identifier="OLD", workspace=workspace, network=0)
    with changes.change(workspace.owner) as ch:
        dept = departments.create(ch, code="IT", name_en="IT")
    before = {}
    for name, grp in [("Needs review", "started"), ("Ready", "unstarted"), ("Shipped", "completed")]:
        state = State.objects.create(name=name, project=project, color="#887766", group=grp, default=grp == "unstarted")
        second_names.put(state, "اسم " + name)
        issue = Issue.objects.create(name=name, project=project, state=state)
        before[issue.id] = state.id
    import_module("projectzero.items.migrations.0020_status_sets_fill").fill(apps, None)
    assert not ProjectStatusSet.objects.filter(project_id=dept.queue_project_id).exists()
    local = ProjectStatusSet.objects.get(project=project).set
    assert local.scope_type == "project"
    assert dict(Issue.objects.filter(project=project).values_list("id", "state_id")) == before
    for link in StateLink.objects.filter(status__set=local):
        assert link.status.name_en == link.state.name and link.status.name_ar == "اسم " + link.state.name
        assert link.status.group == link.state.group and link.status.color == link.state.color
        assert link.status.sort_order == link.state.sequence and link.status.is_default == link.state.default


@pytest.mark.feature("statuses")
def test_200_projects_share_an_edit(workspace):
    standard = sets.standard()
    projects = Project.objects.bulk_create(
        Project(name=f"Site {i}", identifier=f"S{i}", workspace=workspace, network=0) for i in range(200)
    )
    ProjectStatusSet.objects.bulk_create(ProjectStatusSet(project=p, set=standard) for p in projects)
    sets._copies(workspace.owner, projects, list(standard.statuses.all()))
    row = standard.statuses.get(group="blocked")
    start = perf_counter()
    with transaction.atomic():
        sets.change(workspace.owner, sets.lock(standard.id), {"name": {"en": "Waiting", "ar": "بانتظار الرد"}}, row.id)
    print("200 project rename seconds", perf_counter() - start)
    assert State.objects.filter(name="Waiting").count() == 200


@pytest.mark.feature("statuses")
def test_move_checks_statuses_and_rejects_stale_and_incomplete_choices(board):
    with changes.change(board.admin) as ch:
        dept = departments.create(ch, code="IT", name_en="IT")
    place = {"department": str(dept.id)}
    give(board.admin, "manager", place)
    call = caller(board.admin)
    target = call("POST", BASE, {"place": place, "name": {"en": "Support"}, "is_standard": True}).json()
    blocked = next(s for s in target["statuses"] if s["group"] == "blocked")
    assert call("DELETE", f"{BASE}{target['id']}/statuses/{blocked['id']}/").status_code == 204
    data = {"id": str(board.project.id), "kind": "project", **place}
    path = f"places/preview/?id={board.project.id}&kind=project&department={dept.id}"
    preview = call("GET", path)
    assert preview.status_code == 200, preview.content
    state = State.objects.get(project=board.project, name="Blocked")
    item = Issue.objects.create(name="Work", project=board.project, state=state)
    stale = call("PUT", "places/", data | {"token": preview.json()["token"]})
    assert refusal(stale) == (409, "preview_changed")
    review = stale.json()["details"]
    missing = next(row for row in review["statuses"]["map"] if not row["to"])
    assert missing["items"] == 1
    data["token"] = review["token"]
    assert refusal(call("PUT", "places/", data)) == (422, "missing_mapping")
    data["status_map"] = {str(board.project.id): {missing["from"]["id"]: target["statuses"][1]["id"]}}
    assert call("PUT", "places/", data).status_code == 204
    item.refresh_from_db()
    assert item.state.name == "Todo" and item.state.pz_status.status.set_id == sets.standard(dept.pk).pk


@pytest.mark.feature("statuses")
def test_formula_sees_blocked_and_not_started(board):
    item = Issue.objects.create(
        name="Approval", project=board.project, state=State.objects.get(project=board.project, name="Blocked")
    )
    call = caller(board.admin)
    body = {"scope": {"project": str(board.project.pk)}, "sample_item": str(item.id)}
    for name, result in [("Blocked", True), ("In progress", False)]:
        answer = call("POST", "formulas/check/", body | {"source": f'{{Status group}} = "{name}"'})
        assert answer.status_code == 200, answer.content
        assert answer.json()["sample_result"]["value"] is result


def test_status_counts_do_not_reveal_sibling_projects_to_readers(board):
    for project in (board.project, board.other):
        Issue.objects.create(project=project, name="Task", state=State.objects.get(project=project, default=True))
    report = caller(board.reader)("GET", board.path).json()["set"]
    assert report["used_by"] == 1
    assert sum(row["items"] for row in report["statuses"]) == 1
    # Whoever changes the organization-wide definition must be warned about its entire impact.
    admin = caller(board.admin)("GET", board.path).json()["set"]
    assert admin["used_by"] == 2
    assert sum(row["items"] for row in admin["statuses"]) == 2
