# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A move takes effect only as shown to the person who makes it."""

from urllib.parse import urlencode
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from projectzero.core.audit_models import AuditEntry
from projectzero.org import access, changes, departments, places
from projectzero.org.models import Folder, ProjectPlace, Team
from projectzero.req.content import assignee
from projectzero.req.service import lifecycle
from projectzero.tests.desk import again, caller, desk, refusal, send  # noqa: F401
from projectzero.tests.give import ORG, give
from plane.db.models import Notification, Project, ProjectMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("places")]


def move(kind, id, department=None, folder=None):
    return {"kind": kind, "id": str(id), "department": department and str(department), "folder": folder and str(folder)}


def preview(call, body):
    return call("GET", "places/preview/?" + urlencode({key: value or "" for key, value in body.items()}))


def confirm(call, body, result):
    return call("PUT", "places/", body | {"token": result["token"]})


@pytest.fixture
def hr(desk):  # noqa: F811
    with changes.change(desk.mona) as ch:
        target = departments.create(ch, code="HR", name_en="HR")
    give(desk.mona, "manager", {"department": target.id})
    return target


@pytest.fixture
def project(desk, workspace):  # noqa: F811
    project = Project.objects.create(name="Plan", identifier="PLAN", workspace=workspace, network=0)
    with changes.automatic():
        ProjectPlace.objects.create(project=project, department=desk.it)
    return project


def test_preview_and_confirm(desk, hr, project, make_user):  # noqa: F811
    call = caller(desk.mona)
    lead = make_user("lead@example.com", display_name="Lead")
    give(lead, "manager", {"department": hr.id})
    with changes.automatic():
        hr.members.create(user=desk.sara)
        desk.it.members.create(user=desk.omar)
        team = Team.objects.create(name_en="Design")
        team.members.create(user=desk.sara)
    give([{"kind": "team", "id": team.id}], "editor", {"department": hr.id})
    give(desk.mona, "manager", {"project": project.id})
    body = move("project", project.id, hr.id)
    result = preview(call, body).json()
    assert result["statuses"] is result["labels"] is None
    assert (result["gain_people"], result["lose_people"], result["keep_people"]) == (2, 1, 1)
    assert {line["who"]["kind"] for line in result["gain"]} == {"person", "team", "department"}
    assert {line["source"]["place"] for line in result["gain"]} == {"HR"}
    assert {line["role"]["key"] for line in result["lose"]} == {"reader"}
    assert any(line["source"]["place"] == "Plan" for line in result["keep"])
    assert {entry["label"] for entry in result["told"]} == {"Mona", "Lead"}
    missing = call("PUT", "places/", body)
    assert refusal(missing) == (409, "preview_changed")
    assert missing.json()["details"] == result
    assert ProjectPlace.objects.get(pk=project.id).department == desk.it
    assert confirm(call, body, result).status_code == 204
    assert ProjectPlace.objects.get(pk=project.id).department == hr
    assert ProjectMember.objects.filter(project=project, member=desk.sara, role=15, is_active=True).exists()
    assert not access.can(desk.omar.id, "project.read", {"project": project.id})
    entry = AuditEntry.objects.get(action="project.moved", target_id=project.id)
    assert entry.actor_id == desk.mona.id and entry.before["department"] == str(desk.it.id)
    assert entry.after["department"] == str(hr.id)
    assert entry.after["gain_people"] == 2 and entry.after["lose_people"] == 1
    assert all(entry.after[group] for group in ("gain", "lose", "keep"))
    assert set(Notification.objects.filter(data__pz__kind="places.moved").values_list("receiver_id", flat=True)) == {
        desk.mona.id,
        lead.id,
    }


def test_token_covers_hidden_members_even_when_count_stays_the_same(desk, hr, project):  # noqa: F811
    with changes.automatic():
        team = Team.objects.create(name_en="Private team")
        team.members.create(user=desk.sara)
    give([{"kind": "team", "id": team.id}], "reader", {"department": hr.id})
    call, body = caller(desk.mona), move("project", project.id, hr.id)
    first = preview(call, body).json()
    with changes.automatic():
        team.members.update(user=desk.omar)
    stale = confirm(call, body, first)
    assert refusal(stale) == (409, "preview_changed")
    second = stale.json()["details"]
    assert second["gain"] == first["gain"] and second["token"] != first["token"]
    assert ProjectPlace.objects.get(pk=project.id).department == desk.it
    assert confirm(call, body, second).status_code == 204


def test_folder_moves_contents_and_counts_hidden_grants(desk, project, hr, make_user):  # noqa: F811
    mover = make_user("mover@example.com")
    for department in (hr, desk.it):
        give(mover, ["dept.structure.manage"], {"department": department.id})
    with changes.automatic():
        folder = Folder.objects.create(department=desk.it, name_en="Reports")
        ProjectPlace.objects.filter(project=project).update(folder=folder)
        hr.members.create(user=desk.sara)
    give(desk.omar, "reader", {"project": project.id})
    call, body = caller(mover), move("folder", folder.id, hr.id)
    answer = preview(call, body)
    assert answer.status_code == 200
    assert b"Plan" not in answer.content and b"Omar" not in answer.content
    assert str(project.id).encode() not in answer.content
    assert answer.json()["keep_people"] == 3
    assert answer.json()["gain_people"] == 1
    assert confirm(call, body, answer.json()).status_code == 204
    assert ProjectPlace.objects.get(project=project).department == hr
    assert access.can(desk.sara.id, "project.read", {"project": project.id})


def test_type_move_releases_requests_and_folder_cannot_leave(desk, hr, make_user):  # noqa: F811
    call = caller(desk.mona)
    with changes.automatic():
        folder = Folder.objects.create(department=desk.it, name_en="Support")
    helper = make_user("support@example.com")
    give(helper, "resolver", {"folder": folder.id})
    body = move("type", desk.laptop.id, desk.it.id, folder.id)
    assert confirm(call, body, preview(call, body).json()).status_code == 204
    sent = send(desk.sara, desk.laptop)
    lifecycle.take(helper, sent.pk)
    assert refusal(preview(call, move("folder", folder.id, hr.id))) == (422, "folder_holds_types")
    assert refusal(preview(call, move("type", desk.laptop.id, hr.id))) == (422, "type_stays_in_department")
    body = move("type", desk.laptop.id, desk.it.id)
    assert confirm(call, body, preview(call, body).json()).status_code == 204
    assert assignee.of(again(sent)) is None and again(sent).status.standard == "open"


def test_rights_and_hidden_destinations(desk, hr, project):  # noqa: F811
    call = caller(desk.sara)
    give(desk.sara, "manager", {"project": project.id})
    body = move("project", project.id, hr.id)
    hidden = preview(call, body)
    assert hidden.status_code == 404 and hidden.content == preview(call, move("project", project.id, uuid4())).content
    give(desk.sara, "maintainer", {"department": hr.id})
    assert preview(call, body).status_code == 403
    give(desk.sara, "maintainer", {"department": desk.it.id})
    assert preview(call, body).status_code == 200
    root = move("project", project.id)
    assert preview(call, root).status_code == 403
    give(desk.sara, ["org.project.create"], ORG)
    assert preview(call, root).status_code == 200
    with changes.automatic():
        folder = Folder.objects.create(department=desk.it, name_en="Support")
    give(desk.sara, "resolver", {"type": desk.laptop.id})
    body = move("type", desk.laptop.id, desk.it.id, folder.id)
    assert preview(call, body).status_code == 403
    give(desk.sara, ["dept.types.manage"], {"department": desk.it.id})
    assert preview(call, body).status_code == 200


def test_mover_whose_own_access_grows_must_give_a_reason(desk, hr, project):  # noqa: F811
    give(desk.sara, "maintainer", {"department": desk.it.id})
    give(desk.sara, "manager", {"department": hr.id})
    call, body = caller(desk.sara), move("project", project.id, hr.id)
    result = preview(call, body).json()
    assert refusal(confirm(call, body, result)) == (422, "reason_required")
    assert ProjectPlace.objects.get(pk=project.id).department == desk.it
    assert confirm(call, body | {"reason": "Taking over support"}, result).status_code == 204
    assert AuditEntry.objects.get(action="project.moved", target_id=project.id).reason == "Taking over support"


def test_queries_do_not_grow_with_the_people(desk, hr, project, make_user):  # noqa: F811
    def queries():
        with CaptureQueriesContext(connection) as captured:
            places.preview(desk.mona.id, "project", project.id, hr.id)
        return len(captured)

    give(desk.sara, "editor", {"department": hr.id})
    before = queries()
    for i in range(5):
        give(make_user(f"member{i}@example.com"), "reader", {"department": hr.id})
    assert queries() == before
