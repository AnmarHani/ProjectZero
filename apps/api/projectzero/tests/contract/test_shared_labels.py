# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


import json
from time import perf_counter
from types import SimpleNamespace
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from django.test import Client

from projectzero.items import labels, second_names
from projectzero.items.label_models import LabelLink, SharedLabel
from projectzero.org import changes, departments
from projectzero.org.models import ProjectPlace
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give
from plane.db.models import Issue, IssueLabel, Label, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("statuses")]


@pytest.fixture
def desk(make_user, workspace):
    admin = workspace.owner
    lead = make_user("lead@labels.example.org")
    maintainer = make_user("maintainer@labels.example.org")
    other = make_user("other@labels.example.org")
    give(admin, "admin", ORG)
    with changes.change(admin) as ch:
        it = departments.create(ch, code="IT", name_en="IT")
        hr = departments.create(ch, code="HR", name_en="HR")
    projects = []
    for dept in (it, hr):
        project = Project.objects.create(name=dept.code, identifier=dept.code + "P", workspace=workspace, network=0)
        State.objects.create(project=project, name="Todo", group="unstarted", default=True, color="#111")
        with changes.automatic():
            ProjectPlace.objects.create(project=project, department=dept)
        projects.append(project)
    web, portal = projects
    give(lead, "manager", {"department": it.id})
    give(maintainer, "maintainer", {"project": web.id})
    return SimpleNamespace(
        lead=lead,
        admin=admin,
        maintainer=maintainer,
        other=other,
        web=web,
        portal=portal,
        it={"department": str(it.id)},
        hr={"department": str(hr.id)},
        path=f"/api/workspaces/northwind/projects/{web.pk}/issue-labels/",
    )


def body(place, name):
    return {"place": place, "name": {"en": name, "ar": "اسم " + name}, "color": "#123456"}


def create(user, place, name):
    reply = caller(user)("POST", "labels/", body(place, name))
    assert reply.status_code == 201, reply.content
    return reply.json()


def listed(user, place):
    return caller(user)("GET", "labels/?" + urlencode({"place": json.dumps(place)}))


def test_scopes_rights_and_reusing_a_local_id(desk):
    existing = Label.objects.create(project=desk.web, name="Urgent", color="#333")
    item = Issue.objects.create(project=desk.web, name="Work")
    attached = IssueLabel.objects.create(label=existing, issue=item, project=desk.web)
    assert caller(desk.lead)("POST", "labels/", body(ORG, "One")).status_code == 403
    assert listed(desk.other, desk.it).status_code == 404
    assert caller(desk.maintainer)("POST", "labels/", body(desk.it, "One")).status_code in (403, 404)
    common = create(desk.admin, ORG, "Urgent")
    assert common["used"] == 1 and common["can"] == ["change", "delete"]
    assert listed(desk.other, ORG).json()[0]["used"] == 0
    assert listed(desk.maintainer, ORG).json()[0]["used"] == 1
    assert Label.objects.filter(name="Urgent").count() == 2
    assert LabelLink.objects.get(label=existing).shared_label_id == SharedLabel.objects.get().id
    local = create(desk.lead, desk.it, "Tech")
    assert local["scope"]["label"] == "IT"
    assert not Label.objects.filter(project=desk.portal, name="Tech").exists()
    assert listed(desk.lead, desk.it).json() == [local]
    assert listed(desk.maintainer, ORG).json()[0]["can"] == []
    path = "labels/" + common["id"] + "/"
    assert caller(desk.lead)("PATCH", path, {"color": "#888"}).status_code == 403
    assert caller(desk.lead)("DELETE", path).status_code == 403
    changed = caller(desk.admin)("PATCH", path, {"name": {"en": "Critical", "ar": "عاجل"}, "color": "#222"})
    assert changed.status_code == 200, changed.content
    assert Label.objects.filter(name="Critical", color="#222").count() == 2
    assert second_names.read("label", [existing.pk])[existing.pk] == "عاجل"
    attached.refresh_from_db()
    assert attached.label_id == existing.id
    refused = caller(desk.admin)("DELETE", path)
    assert refusal(refused) == (409, "label_in_use") and refused.json()["details"]["used"] == 1
    assert caller(desk.admin)("DELETE", path + "?force=1").status_code == 204
    assert not Label.objects.filter(name="Critical").exists()
    assert not IssueLabel.objects.filter(issue=item).exists()


def test_project_cannot_change_or_delete_a_shared_copy(desk):
    create(desk.lead, desk.it, "Tech")
    client = Client()
    client.force_login(desk.maintainer)
    made = client.post(desk.path, {"name": "Local", "color": "#ABC"}, content_type="application/json")
    assert made.status_code == 201, made.content
    answer = client.get(desk.path)
    assert answer.status_code == 200, answer.content
    copy, own = answer.json()
    assert copy["from"] == {"kind": "department", "id": desk.it["department"], "label": "IT"}
    assert own["from"] is None
    path = desk.path + copy["id"] + "/"
    assert refusal(client.patch(path, {"name": "Edited"}, content_type="application/json")) == (
        409,
        "label_comes_from_above",
    )
    assert refusal(client.delete(path)) == (409, "label_comes_from_above")
    assert client.delete(desk.path + own["id"] + "/").status_code == 204
    client.force_login(desk.other)
    assert client.get(desk.path).status_code == 404 and client.delete(path).status_code == 404


@pytest.mark.feature("statuses")
def test_moving_preserves_the_used_label_drops_an_unused_one_and_adds_the_new_department(desk):
    give(desk.lead, "manager", desk.hr)
    for name in ["Stay", "Drop"]:
        create(desk.lead, desk.it, name)
    create(desk.lead, desk.hr, "Arrive")
    create(desk.admin, ORG, "All")
    used = Label.objects.get(project=desk.web, name="Stay")
    item = Issue.objects.create(name="Work", project=desk.web)
    call = caller(desk.lead)
    data = {"id": str(desk.web.id), "kind": "project", **desk.hr}
    before = call("GET", "places/preview/?" + urlencode(data))
    assert before.status_code == 200, before.content
    IssueLabel.objects.create(project=desk.web, issue=item, label=used)
    stale = call("PUT", "places/", data | {"token": before.json()["token"]})
    assert refusal(stale) == (409, "preview_changed")
    review = stale.json()["details"]
    assert {key: [r["label"] for r in rows] for key, rows in review["labels"].items()} == {
        "stay": ["Stay"],
        "go": ["Drop"],
        "arrive": ["Arrive"],
    }
    answer = call("PUT", "places/", data | {"token": review["token"]})
    assert answer.status_code == 204, answer.content
    assert IssueLabel.objects.get(issue=item).label == used
    assert not LabelLink.objects.filter(label=used).exists()
    assert set(Label.objects.filter(project=desk.web).values_list("name", flat=True)) == {"Stay", "Arrive", "All"}
    assert (
        Label.objects.filter(project=desk.web, pz_shared__shared_label__department_id=desk.hr["department"]).count()
        == 1
    )


def test_new_project_gets_organization_and_department_copies(desk):
    create(desk.admin, ORG, "All")
    create(desk.lead, desk.it, "IT only")
    client = Client()
    client.force_login(desk.lead)
    answer = client.post(
        "/api/workspaces/northwind/projects/",
        {"name": "New", "identifier": "NEW", **desk.it},
        content_type="application/json",
    )
    assert answer.status_code == 201, answer.content
    assert set(Label.objects.filter(project_id=answer.json()["id"]).values_list("name", flat=True)) == {
        "All",
        "IT only",
    }


def test_creating_one_label_across_300_projects_with_40_labels(workspace):
    projects = Project.objects.bulk_create(
        Project(name=f"Site {i}", identifier=f"S{i}", network=0, workspace=workspace) for i in range(300)
    )
    definitions = SharedLabel.objects.bulk_create(
        SharedLabel(scope_type="organization", name_en=f"Existing {i}", color="#000") for i in range(40)
    )
    labels._copies(workspace.owner, projects, definitions)
    assert LabelLink.objects.count() == 12000
    give(workspace.owner, "admin", ORG)
    start = perf_counter()
    created = create(workspace.owner, ORG, "New")
    print("300 projects with 40 labels, add one seconds", perf_counter() - start)
    assert LabelLink.objects.filter(shared_label_id=created["id"]).count() == 300


def test_one_organization_label_and_the_department_label_returns_when_free(desk):
    local = create(desk.lead, desk.it, "Shared")
    higher = create(desk.admin, ORG, "Shared")
    row = Label.objects.get(project=desk.web, name="Shared")
    assert str(row.pz_shared.shared_label_id) == higher["id"]
    assert labels.matching_copy(desk.web, "اسم Shared") == row
    assert caller(desk.admin)("DELETE", "labels/" + higher["id"] + "/").status_code == 204
    restored = Label.objects.get(project=desk.web, name="Shared")
    assert str(restored.pz_shared.shared_label_id) == local["id"]
    assert not Label.objects.filter(project=desk.portal, name="Shared").exists()


def test_a_label_lies_only_under_a_label_of_its_own_project(desk):
    ours, theirs, label = (
        Label.objects.create(project=project, name=name)
        for project, name in ((desk.web, "Ours"), (desk.portal, "Theirs"), (desk.web, "Label"))
    )
    client = Client()
    client.force_login(desk.lead)

    def put(method, address, parent):
        answer = client.generic(method, address, json.dumps({"name": "New", "parent": str(parent)}), "application/json")
        return answer.status_code, answer.content.decode().replace(str(parent), "ID")

    for method, address in (("POST", desk.path), ("PATCH", f"{desk.path}{label.pk}/")):
        unknown = put(method, address, uuid4())
        assert unknown[0] == 400 and put(method, address, theirs.pk) == unknown
    label.refresh_from_db()
    assert (label.name, label.parent_id, Label.objects.count()) == ("Label", None, 3)
    assert put("PATCH", f"{desk.path}{label.pk}/", ours.pk)[0] == 200
    label.refresh_from_db()
    assert label.parent_id == ours.pk
