# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone

from orgdesk.items import meetings
from orgdesk.items.meeting_models import Meeting
from orgdesk.org import access, changes
from orgdesk.org.models import ItemAccess
from orgdesk.tests.desk import caller, desk, refusal, send  # noqa: F401
from orgdesk.tests.give import ORG, give
from plane.db.models import Issue, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

START = datetime(2027, 1, 10, 9, tzinfo=UTC)
PERSON = {
    "kind": "invitee",
    "name": "Lina",
    "email": "lina@example.org",
    "user_id": None,
    "answers": [{"question": "Topic", "answer": "Prices"}],
}


@pytest.fixture
def project(workspace):
    def make(code):
        return Project.objects.create(name=f"Project {code}", identifier=code, workspace=workspace, network=0)

    return make


@pytest.fixture
def web(project):
    return project("WEB")


@pytest.fixture
def sara(make_user, web):
    """Works in the project."""
    sara = make_user("sara@example.com")
    give(sara, "member", {"project": web.id})
    return sara


def item(project):
    return Issue.objects.create(name="Kick-off", project=project)


def make_meeting(issue, **values):
    times = {"starts_at": START, "ends_at": START + timedelta(hours=1)}
    Meeting.objects.create(issue=issue, **times | values)
    return issue


def read(user, *ids):
    return caller(user)("POST", "meetings/read/", {"ids": [str(id) for id in ids]})


@pytest.mark.fr("FR-04.11")
def test_emergency_access_opens_nothing_here(web, make_user):
    """Only the page of the item shows it, and records each time."""
    meeting, admin = make_meeting(item(web), people=[PERSON]), make_user("admin@example.com")
    give(admin, "org_admin", ORG)
    with changes.automatic():
        until = timezone.now() + timedelta(hours=1)
        ItemAccess.objects.create(issue=meeting, user=admin, reason="x", expires_at=until)
    assert access.can_open(admin.id, meeting.id)
    assert read(admin, meeting.id).json() == {"meetings": {}}


@pytest.mark.fr("FR-33.2")
def test_a_member_reads_a_meeting(web, sara):
    planned = make_meeting(item(web), place_kind="physical", place="Room 4", people=[PERSON], more_people=2)
    cancelled = make_meeting(
        item(web),
        place_kind="online",
        join_url="https://example.com/1",
        hosts=[{"name": "Huda", "user_id": None}],
        moved_at=START - timedelta(days=2),
        moved_from=START - timedelta(days=1),
        cancelled_at=START - timedelta(hours=1),
        cancelled_by="host",
        cancel_reason="Ill",
    )
    answer = read(sara, planned.id, cancelled.id)
    assert answer.status_code == 200
    assert answer.json()["meetings"] == {
        str(planned.id): {
            "item_id": str(planned.id),
            "starts_at": "2027-01-10T09:00:00Z",
            "ends_at": "2027-01-10T10:00:00Z",
            "place_kind": "physical",
            "place": "Room 4",
            "join_url": "",
            "hosts": [],
            "people": [PERSON],
            "more_people": 2,
            "moved": None,
            "cancelled": None,
            "emptied": "",
            "can_edit": True,
        },
        str(cancelled.id): {
            "item_id": str(cancelled.id),
            "starts_at": "2027-01-10T09:00:00Z",
            "ends_at": "2027-01-10T10:00:00Z",
            "place_kind": "online",
            "place": "",
            "join_url": "https://example.com/1",
            "hosts": [{"name": "Huda", "user_id": None}],
            "people": [],
            "more_people": 0,
            "moved": {"at": "2027-01-08T09:00:00Z", "from": "2027-01-09T09:00:00Z"},
            "cancelled": {"at": "2027-01-10T08:00:00Z", "by": "host", "reason": "Ill"},
            "emptied": "",
            "can_edit": True,
        },
    }


@pytest.mark.fr("FR-33.24")
def test_one_cannot_tell_why_a_meeting_is_missing(web, sara, project):
    closed, deleted = make_meeting(item(project("OPS")), people=[PERSON]), make_meeting(item(web), people=[PERSON])
    Issue.objects.filter(id=deleted.id).delete()
    answers = [read(sara, id) for id in (closed.id, uuid.uuid4(), item(web).id, deleted.id)]
    assert {(answer.status_code, answer.content) for answer in answers} == {(200, b'{"meetings":{}}')}


@pytest.mark.fr("FR-33.24")
def test_a_request_is_no_meeting_here(desk):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    make_meeting(request.issue, people=[PERSON])
    assert read(desk.sara, request.issue_id).json() == {"meetings": {}}
    assert caller(desk.sara)("GET", "meetings/meta/").json()["in_use"] is False


def test_what_cannot_be_asked(web, sara, client):
    assert read(sara, *[item(web).id] * 200).status_code == 200
    assert refusal(read(sara, *[uuid.uuid4()] * 201)) == (422, "too_many_ids")
    assert refusal(read(sara, "x")) == (422, "invalid")
    assert refusal(caller(sara)("POST", "meetings/read/", [])) == (422, "invalid")
    assert client.post("/api/od/meetings/read/", {}).status_code == 401
    assert client.get("/api/od/meetings/meta/").status_code == 401


@pytest.mark.fr("FR-33.3")
def test_who_can_change_it(web, sara, make_user):
    viewer = make_user("viewer@example.com")
    give(viewer, "viewer", {"project": web.id})
    meeting = make_meeting(item(web)).id

    def can_edit(user):
        return read(user, meeting).json()["meetings"][str(meeting)]["can_edit"]

    assert (can_edit(viewer), can_edit(sara)) == (False, True)


@pytest.mark.fr("FR-33.4")
def test_meta(web, sara, project):
    ask = caller(sara)
    make_meeting(item(project("OPS")))
    none = {"type_id": str(meetings.meeting_type().issue_type_id), "in_use": False}
    assert ask("GET", "meetings/meta/").json() == none, "there is one in a project that is closed to her"
    meeting = make_meeting(item(web))
    assert ask("GET", "meetings/meta/").json() == none | {"in_use": True}
    Issue.objects.filter(id=meeting.id).delete()
    assert ask("GET", "meetings/meta/").json() == none
