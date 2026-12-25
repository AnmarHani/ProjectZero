# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from projectzero.items import meetings, plane_create
from projectzero.items.field_models import ItemType
from projectzero.items.meeting_models import Meeting
from projectzero.org import changes as org_changes
from projectzero.org.models import Department, ProjectPlace
from projectzero.proj.tpl.planner import Target
from projectzero.tests.desk import caller, desk, refusal, send  # noqa: F401
from projectzero.tests.give import give, lend
from projectzero.tests.office import make_project
from plane.app.serializers import IssueCreateSerializer
from plane.db.models import Issue, IssueType, WorkspaceMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("request_types")]

REVIEW = {"name_en": "Review", "name_ar": "مراجعة", "is_milestone": False}
AS_MADE = {"color": "", "is_active": True}
NO_TYPE = {"type_id": None, "applicable": True, "can_edit": True}
SPECIAL = {"type_id": None, "applicable": False, "can_edit": False}


@pytest.fixture
def team(workspace, make_user):
    project = make_project(workspace, "Website", "WEB")
    manager, editor, reader = (make_user(f"{name}@work.example") for name in ("manager", "editor", "reader"))
    for user, role in ((manager, "manager"), (editor, "editor"), (reader, "reader")):
        give(user, role, {"project": project.id})
    item = Issue.objects.create(name="Design", project=project)
    return SimpleNamespace(
        project=project,
        item=item,
        manager=caller(manager),
        editor=caller(editor),
        reader=caller(reader),
        types=f"projects/{project.id}/task-types/",
        assignment=f"projects/{project.id}/items/{item.id}/task-type/",
        person=editor,
        owner=manager,
    )


@pytest.fixture
def review(team):
    answer = team.manager("POST", team.types, REVIEW | {"name_en": "  Review "})
    assert answer.status_code == 201, answer.content
    return answer.json()["id"]


def test_template_choices_share_the_plan_scope_and_omit_requests_and_retired_types(team, review, make_user):
    with org_changes.automatic():
        dept = Department.objects.create(name_en="Sales", code="SL")
        ProjectPlace.objects.create(project=team.project, department=dept)
    for name, category in (("Bug", "issue"), ("Private", "request"), ("Retired", "task")):
        kind = IssueType.objects.create(name=name, workspace=team.project.workspace, is_active=name != "Retired")
        ItemType.objects.create(name_en=name, department=dept, issue_type=kind, category=category)
    meetings.meeting_type()
    path = f"{team.types}?template=1"
    choices = team.reader("GET", path).json()["results"]
    assert {row["key"] or row["name_en"]: row["scope"] for row in choices} == {
        "Review": "project",
        "Bug": "department",
        "meeting": "builtin",
    }
    plan = Target(team.person, team.project)
    assert "bug" in plan.types and "private" not in plan.types and "retired" not in plan.types
    guest = make_user("guest@work.example")
    lend(guest, team.item.id)
    assert refusal(caller(guest)("GET", path)) == (404, "not_found")


def test_money_rule_in_the_editor_knows_the_currency(team):
    body = {
        "variables": [{"key": "cost", "type": "money", "currency": "SAR"}],
        "rule": "{{cost}} * 0.1",
        "wants": "any",
        "sample": {"values": {"cost": "120.00"}},
    }
    answer = team.editor("POST", "templates/rules/check/", body).json()
    assert answer["ok"] and answer["result"] == "12"
    body["variables"].append({"key": "other", "type": "money", "currency": "USD"})
    body["rule"] = "{{cost}} + {{other}}"
    assert not team.editor("POST", "templates/rules/check/", body).json()["ok"]


def test_create_assign_rename_and_clear(team, review):
    assert team.manager("GET", team.types).json() == {
        "can_manage": True,
        "results": [REVIEW | AS_MADE | {"id": review}],
    }
    assert team.editor("GET", team.assignment).json() == NO_TYPE
    assigned = team.editor("PUT", team.assignment, {"type_id": review})
    assert assigned.status_code == 200 and assigned.json() == NO_TYPE | {"type_id": review}
    team.item.refresh_from_db()
    assert str(team.item.type_id) == review
    assert team.item.updated_by == team.person
    assert team.item.state == team.project.states["unstarted"]

    renamed = {"name_en": "", "name_ar": " مرحلة ", "is_milestone": True}
    answer = team.manager("PUT", f"{team.types}{review}/", renamed)
    expected = renamed | AS_MADE | {"name_ar": "مرحلة", "id": review}
    assert answer.status_code == 200 and answer.json() == expected
    assert IssueType.objects.get(id=review).name == "مرحلة"
    assert team.reader("GET", team.types).json() == {"can_manage": False, "results": [expected]}
    assert team.reader("GET", team.assignment).json() == NO_TYPE | {"can_edit": False, "type_id": review}
    assert team.editor("PUT", team.assignment, {"type_id": None}).json() == NO_TYPE
    team.item.refresh_from_db()
    assert team.item.type_id is None


def test_colour_is_kept_when_only_the_name_changes(team, review):
    path = f"{team.types}{review}/"
    assert team.manager("PUT", path, REVIEW | {"color": "#1A2b3c"}).json()["color"] == "#1A2b3c"
    assert team.manager("PUT", path, REVIEW | {"name_en": "Check"}).json()["color"] == "#1A2b3c"
    assert team.manager("PUT", path, REVIEW | {"color": ""}).json()["color"] == ""
    for wrong in ("red", "#12", "#1234567", "url(x)", 5, ["#112233"]):
        assert refusal(team.manager("PUT", path, REVIEW | {"color": wrong})) == (422, "invalid")


def test_a_type_that_is_switched_off_stays_on_its_items_and_is_offered_nowhere(team, review):
    team.editor("PUT", team.assignment, {"type_id": review})
    path = f"{team.types}{review}/"
    assert team.manager("PUT", path, REVIEW | {"is_active": False}).json()["is_active"] is False
    assert team.reader("GET", team.types).json()["results"] == [
        REVIEW | {"id": review, "color": "", "is_active": False}
    ]
    assert team.reader("GET", f"{team.types}?template=1").json()["results"] == []
    assert "review" not in Target(team.person, team.project).types
    assert team.editor("GET", team.assignment).json() == NO_TYPE | {"type_id": review}
    assert team.editor("PUT", team.assignment, {"type_id": review}).status_code == 200

    team.editor("PUT", team.assignment, {"type_id": None})
    assert refusal(team.editor("PUT", team.assignment, {"type_id": review})) == (404, "not_found")
    # Its name stays taken, because it can come back.
    assert refusal(team.manager("POST", team.types, REVIEW)) == (409, "name_taken")
    team.manager("PUT", path, REVIEW | {"is_active": True})
    assert team.editor("PUT", team.assignment, {"type_id": review}).status_code == 200


def test_order(team, review):
    ids = [review] + [
        team.manager("POST", team.types, REVIEW | {"name_en": name, "name_ar": ""}).json()["id"]
        for name in ("Bug", "Launch")
    ]
    listed = lambda: [row["id"] for row in team.reader("GET", team.types).json()["results"]]  # noqa: E731
    assert listed() == ids
    answer = team.manager("PUT", team.types, {"order": ids[::-1]})
    assert [row["id"] for row in answer.json()["results"]] == ids[::-1] == listed()
    last = team.manager("POST", team.types, REVIEW | {"name_en": "Idea", "name_ar": ""}).json()["id"]
    assert listed() == [*ids[::-1], last]
    offered = team.reader("GET", f"{team.types}?template=1").json()["results"]
    assert [row["id"] for row in offered] == listed()

    for stale in (ids, [*ids, ids[0]], [*ids, str(uuid.uuid4())]):
        assert refusal(team.manager("PUT", team.types, {"order": stale})) == (409, "order_changed")
    for wrong in ({}, [], {"order": "x"}, {"order": ["x"]}):
        assert refusal(team.manager("PUT", team.types, wrong)) == (422, "invalid")
    assert team.editor("PUT", team.types, {"order": listed()}).status_code == 403
    assert listed() == [*ids[::-1], last]


def test_names_and_milestone_must_be_valid(team, review):
    for invalid in (
        [],
        {},
        {"name_en": "New"},
        REVIEW | {"name_en": " ", "name_ar": ""},
        REVIEW | {"name_ar": "س" * 256},
        REVIEW | {"name_en": 4},
        REVIEW | {"is_milestone": "true"},
    ):
        assert refusal(team.manager("POST", team.types, invalid)) == (422, "invalid")
    for reserved in ("TASK ", "مهمة", " meeting ", "اجتماع", "rEvIew", " مراجعة "):
        body = REVIEW | {"name_en": "", "name_ar": reserved}
        assert refusal(team.manager("POST", team.types, body)) == (409, "name_taken")
    second = {"name_en": "Launch", "name_ar": "", "is_milestone": True}
    other = team.manager("POST", team.types, second).json()["id"]
    assert team.manager("PUT", f"{team.types}{other}/", REVIEW).status_code == 409
    assert team.manager("PUT", f"{team.types}{review}/", REVIEW).status_code == 200
    assert set(IssueType.objects.values_list("name", flat=True)) == {"Review", "Launch"}


def test_access(team, review, make_user, client):
    for call in (team.editor, team.reader):
        assert call("POST", team.types, REVIEW).status_code == 403
        assert call("PUT", f"{team.types}{review}/", REVIEW).status_code == 403
    assert team.reader("PUT", team.assignment, {"type_id": review}).status_code == 403
    assert client.get(f"/api/pz/{team.types}").status_code == 401
    guest = make_user("guest@work.example")
    lend(guest, team.item.id)
    for path in (team.types, team.assignment):
        assert refusal(caller(guest)("GET", path)) == (404, "not_found")
    assert caller(guest)("PUT", team.assignment, {"type_id": review}).status_code == 404
    team.item.refresh_from_db()
    assert team.item.type_id is None


def test_type_and_item_must_belong_to_this_project_even_with_access_to_both(team, review, workspace):
    other = make_project(workspace, "Shop", "SHOP")
    give(team.owner, "manager", {"project": other.id})
    types = f"projects/{other.id}/task-types/"
    assert team.manager("GET", types).json()["results"] == []
    assert team.manager("PUT", f"{types}{review}/", REVIEW).status_code == 404
    wrong = f"projects/{other.id}/items/{team.item.id}/task-type/"
    assert team.manager("GET", wrong).status_code == 404
    assert team.manager("PUT", wrong, {"type_id": review}).status_code == 404
    assert "review" not in Target(team.owner, other).types
    own = team.manager("POST", types, REVIEW).json()["id"]
    assert team.manager("PUT", team.assignment, {"type_id": own}).status_code == 404
    assert team.manager("GET", team.assignment).json() == NO_TYPE
    Issue.objects.filter(id=team.item.id).update(type_id=own)
    assert team.manager("GET", team.assignment).json() == SPECIAL
    assert team.manager("PUT", team.assignment, {"type_id": review}).status_code == 403


def test_protected_types_cannot_be_assigned_renamed_or_replaced(team, review):
    meeting = meetings.meeting_type()
    issue = IssueType.objects.create(name="Issue", workspace=team.project.workspace)
    ItemType.objects.create(project=team.project, category="issue", issue_type=issue, name_en="Issue")
    assert team.manager("GET", team.types).json()["results"] == [REVIEW | AS_MADE | {"id": review}]
    for kind in (meeting.issue_type_id, issue.id):
        assert team.manager("PUT", f"{team.types}{kind}/", REVIEW).status_code == 404
        Issue.objects.filter(id=team.item.id).update(type_id=None)
        assert team.manager("PUT", team.assignment, {"type_id": str(kind)}).status_code == 404
        Issue.objects.filter(id=team.item.id).update(type_id=kind)
        assert team.editor("GET", team.assignment).json() == SPECIAL
        for wanted in (None, review):
            assert team.editor("PUT", team.assignment, {"type_id": wanted}).status_code == 403
        team.item.refresh_from_db()
        assert team.item.type_id == kind

    Issue.objects.filter(id=team.item.id).update(type_id=None)
    now = timezone.now()
    Meeting.objects.create(issue=team.item, starts_at=now, ends_at=now + timedelta(hours=1))
    assert team.editor("GET", team.assignment).json() == SPECIAL
    assert team.editor("PUT", team.assignment, {"type_id": review}).status_code == 403


def test_requests_stay_in_the_queue(team, review, desk):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    path = f"projects/{desk.it.queue_project_id}/items/{request.issue_id}/task-type/"
    assert caller(desk.sara)("GET", path).status_code == 404
    assert team.manager("PUT", path, {"type_id": review}).status_code == 404
    assert team.manager("PUT", team.assignment, {"type_id": str(request.issue.type_id)}).status_code == 404


def test_invalid_input_never_clears_a_type(team, review):
    team.editor("PUT", team.assignment, {"type_id": review})
    for body in ({}, {"type_id": ""}, {"type_id": "bad-id"}, {"type": None}):
        assert team.editor("PUT", team.assignment, body).status_code == 422
    assert team.editor("PUT", team.assignment, {"type_id": str(uuid.uuid4())}).status_code == 404
    team.item.refresh_from_db()
    assert str(team.item.type_id) == review
    for changes in ({"is_draft": True}, {"is_draft": False, "archived_at": timezone.localdate()}):
        Issue.objects.filter(id=team.item.id).update(**changes)
        assert team.editor("PUT", team.assignment, {"type_id": None}).status_code == 404


def test_native_writes_cannot_assign_or_clear_a_type(team, review, client):
    client.force_login(team.person)
    url = f"/api/workspaces/northwind/projects/{team.project.id}/issues/"
    meeting = str(meetings.meeting_type().issue_type_id)
    for wanted in (meeting, review, str(uuid.uuid4()), "bad-id"):
        body = {"name": "Copy", "type": wanted, "type_id": wanted}
        made = client.post(url, body, content_type="application/json")
        assert made.status_code == 201, made.content
        assert Issue.objects.get(id=made.json()["id"]).type_id is None
    for original, wanted in ((meeting, review), (review, None), (review, meeting)):
        Issue.objects.filter(id=team.item.id).update(type_id=original)
        changed = client.patch(
            f"{url}{team.item.id}/", {"name": "Changed", "type": wanted}, content_type="application/json"
        )
        assert changed.status_code == 204, changed.content
        team.item.refresh_from_db()
        assert team.item.name == "Changed" and str(team.item.type_id) == original


def test_native_draft_and_publish_cannot_assign_a_type(team, review, client):
    client.force_login(team.person)
    WorkspaceMember.objects.get_or_create(workspace=team.project.workspace, member=team.person, defaults={"role": 15})
    url = "/api/workspaces/northwind/"
    body = {"name": "Publish", "type": review, "type_id": review, "project_id": str(team.project.id)}
    draft = client.post(f"{url}draft-issues/", body, content_type="application/json")
    assert draft.status_code == 201 and draft.json()["type_id"] is None
    published = client.post(f"{url}draft-to-issue/{draft.json()['id']}/", body, content_type="application/json")
    assert published.status_code == 201, published.content
    assert Issue.objects.get(pk=published.json()["id"]).type_id is None


def test_a_native_edit_started_before_assignment_keeps_the_new_type(team, review):
    patch = IssueCreateSerializer(
        team.item, data={"name": "Revised"}, partial=True, context={"project_id": team.project.id}
    )
    patch.is_valid(raise_exception=True)
    assert team.editor("PUT", team.assignment, {"type_id": review}).status_code == 200
    patch.save()
    team.item.refresh_from_db()
    assert str(team.item.type_id) == review and team.item.name == "Revised"


def test_template_runner_keeps_the_type_resolved_for_its_project(team, review):
    kind = Target(team.owner, team.project).types["review"]
    item = plane_create.create_item(team.project, {"name": "Review plan", "type": str(kind.issue_type_id)})
    assert str(item.type_id) == review
