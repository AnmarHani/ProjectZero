# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from crum import impersonate

from projectzero.items.calendly import personal
from projectzero.items.meeting_models import Meeting
from projectzero.items.personal_models import PersonalTask
from projectzero.org import access, changes
from projectzero.org.models import Person
from projectzero.tests.contract.test_calendly_connection import TOKEN, calendly  # noqa: F401
from projectzero.tests.contract.test_calendly_reading import INVITEE, books
from projectzero.tests.contract.test_personal_calendly import booking
from projectzero.tests.desk import caller
from projectzero.tests.give import ORG, give
from projectzero.tests.office import make_project
from plane.db.models import Issue, Notification, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

CALENDAR = "meetings/calendar/"
START = datetime(2027, 1, 10, 9, tzinfo=UTC)
END = START + timedelta(hours=1)
PLACE = "Room 4"
JOIN = "https://example.org/join/briefing"


def appointment(*attendees, starts=START, ends=END):
    return {
        "id": str(uuid4()),
        "title": "Weekly briefing",
        "starts_at": starts.isoformat(),
        "ends_at": ends.isoformat(),
        "place": PLACE,
        "join_url": JOIN,
        "attendee_ids": [str(person.id) for person in attendees],
    }


def calendar_url(starts=START, ends=END):
    return f"{CALENDAR}?{urlencode({'start': starts.isoformat(), 'end': ends.isoformat()})}"


def read_calendar(user, starts=START, ends=END):
    response = caller(user)("GET", calendar_url(starts, ends))
    assert response.status_code == 200, response.content
    return response.json()


def create_meeting(owner, body):
    response = caller(owner)("POST", CALENDAR, body)
    assert response.status_code == 201, response.content
    return response.json()


@pytest.mark.feature("meetings")
def test_host_and_attendees_see_one_record_and_only_the_host_can_change_it(workspace, make_user):
    owner = make_user("host@example.org", display_name="Host")
    guest = make_user("guest@example.org", display_name="Guest")
    coworker = make_user("coworker@example.org", display_name="Coworker")
    body = appointment(guest, owner, guest, coworker)
    created = create_meeting(owner, body)
    meeting_url = f"{CALENDAR}{created['id']}/"

    assert created["id"] == body["id"]
    assert created["host"] == {"id": str(owner.id), "name": "Host"}
    ids = [person["id"] for person in created["attendees"]]
    assert len(ids) == len(set(ids))
    assert {str(guest.id), str(coworker.id)} <= set(ids)
    assert created["hosting"] is True and created["can_edit"] is True
    assert created["item_key"] is None

    replay = caller(owner)("POST", CALENDAR, body)
    assert replay.status_code == 200, replay.content
    assert replay.json() == created
    amended = caller(owner)("POST", CALENDAR, body | {"title": "Changed on a retry"})
    assert amended.status_code == 200 and amended.json()["title"] == created["title"]
    other_owner = caller(guest)("POST", CALENDAR, body | {"attendee_ids": []})
    assert other_owner.status_code == 404, other_owner.content
    assert Meeting.objects.filter(owner=owner).count() == 1
    assert not Issue.objects.exists()

    for attendee in (guest, coworker):
        [row] = read_calendar(attendee)["results"]
        assert row["id"] == created["id"]
        assert row["attending"] is True and row["hosting"] is False and row["can_edit"] is False
        for method, payload in (("PUT", body | {"title": "Edited by attendee"}), ("DELETE", None)):
            response = caller(attendee)(method, meeting_url, payload)
            assert response.status_code in (403, 404), response.content

    changed_body = appointment(coworker) | {"id": created["id"], "title": "Rescheduled briefing"}
    changed = caller(owner)("PUT", meeting_url, changed_body)
    assert changed.status_code == 200, changed.content
    assert changed.json()["title"] == changed_body["title"]
    assert read_calendar(guest)["results"] == []
    assert [row["id"] for row in read_calendar(coworker)["results"]] == [created["id"]]

    assert caller(owner)("DELETE", meeting_url).status_code == 204
    assert read_calendar(owner)["results"] == []
    assert read_calendar(coworker)["results"] == []
    assert not Notification.objects.exists()


@pytest.mark.feature("meetings")
def test_calendar_sharing_is_explicit_read_only_and_nontransitive(workspace, make_user):
    owner = make_user("host@example.org", display_name="Host")
    guest = make_user("guest@example.org", display_name="Guest")
    manager = make_user("manager@example.org", display_name="Manager")
    other = make_user("other@example.org")
    org_admin = make_user("admin@example.org")
    with changes.automatic():
        Person.objects.filter(user=owner).update(manager=manager)
    give(org_admin, "admin", ORG)
    created = create_meeting(owner, appointment(guest))
    PersonalTask(owner=owner, title="Private personal task").save()

    for viewer in (manager, other, org_admin):
        assert read_calendar(viewer)["results"] == []

    grant = f"meetings/shares/{manager.id}/"
    for _ in range(2):
        response = caller(owner)("PUT", grant)
        assert response.status_code == 204, response.content
    # The viewer's own grant cannot forward access received from the host.
    assert caller(manager)("PUT", f"meetings/shares/{other.id}/").status_code == 204

    [shared] = read_calendar(owner)["shared_with"]
    assert shared == {"id": str(manager.id), "name": "Manager"}
    visible = read_calendar(manager)
    assert visible["shared_by"] == [{"id": str(owner.id), "name": "Host"}]
    [row] = visible["results"]
    for field in ("id", "title", "host", "attendees", "place", "join_url", "starts_at", "ends_at"):
        assert row[field] == created[field]
    assert row["shared_by"] == [str(owner.id)]
    assert row["can_edit"] is False and row["hosting"] is False and row["attending"] is False
    assert read_calendar(other)["results"] == []
    assert read_calendar(org_admin)["results"] == []

    meeting_url = f"{CALENDAR}{row['id']}/"
    random_url = f"{CALENDAR}{uuid4()}/"
    for method, body in (("DELETE", None), ("PUT", appointment(guest))):
        unknown = caller(other)(method, random_url, body)
        hidden = caller(other)(method, meeting_url, body)
        assert (hidden.status_code, hidden.content) == (unknown.status_code, unknown.content)
        assert hidden.status_code == 404

    assert caller(owner)("DELETE", grant).status_code == 204
    assert read_calendar(manager)["results"] == []
    assert read_calendar(manager)["shared_by"] == []
    assert read_calendar(owner)["shared_with"] == []
    assert [row["id"] for row in read_calendar(guest)["results"]] == [created["id"]]


@pytest.mark.feature("meetings")
def test_shared_calendar_hides_an_email_only_calendly_guest(workspace, make_user, calendly):  # noqa: F811
    host = make_user("host@example.org")
    reader = make_user("reader@example.org")
    address = "external-guest@example.org"
    assert caller(host)("PUT", "meetings/calendly/", {"token": TOKEN}).status_code == 200
    event = booking(event_guests=[{"email": address}])
    books(calendly, event)
    assert personal.run_due() == 1
    meeting = Meeting.objects.get(source_event=event["uri"])
    assert meeting.owner == host
    assert any(person["email"] == address and person["user_id"] is None for person in meeting.people)

    assert caller(host)("PUT", f"meetings/shares/{reader.id}/").status_code == 204
    response = caller(reader)("GET", calendar_url(meeting.starts_at, meeting.ends_at))
    assert response.status_code == 200, response.content
    [row] = response.json()["results"]
    assert row["id"] == str(meeting.id)
    assert row["shared_by"] == [str(host.id)]
    assert {"id": None, "name": INVITEE["name"]} in row["attendees"]
    assert {"id": None, "name": "Guest"} in row["attendees"]
    assert address.encode() not in response.content


@pytest.mark.feature("meetings", "dashboards")
def test_email_change_revokes_matched_attendance_but_keeps_id_invitations(workspace, make_user):
    host = make_user("host@example.org")
    attendee = make_user("attendee@example.org", display_name="Attendee")
    coworker = make_user("coworker@example.org", display_name="Coworker")
    reader = make_user("reader@example.org")
    imported = Meeting.objects.create(
        owner=host,
        is_personal=True,
        title="Imported appointment",
        starts_at=START,
        ends_at=END,
        source_event="https://api.calendly.com/scheduled_events/calendar-personal",
        people=[
            {"kind": "invitee", "user_id": str(person.id), "email": person.email.upper(), "name": person.display_name}
            for person in (attendee, coworker)
        ],
    )
    explicit = create_meeting(host, appointment(attendee))
    assert caller(attendee)("PUT", f"meetings/shares/{reader.id}/").status_code == 204

    def visible(user, **filters):
        rows = read_calendar(user)["results"]
        spec = {"source": "meetings", "measures": [{"fn": "count"}], "filters": filters}
        response = caller(user)("POST", "dashboards/preview/", {"kind": "number", "spec": spec})
        assert response.status_code == 200, response.content
        result = response.json()
        assert result["error"] is None, result
        return {row["id"] for row in rows}, result["total"]["values"]

    both = ({str(imported.id), explicit["id"]}, [2])
    assert visible(attendee) == visible(reader, calendar_id__in=str(attendee.id)) == both

    User.objects.filter(pk=attendee.id).update(email="new-address@example.org")

    actual = {
        "attendee": visible(attendee),
        "reader": visible(reader, calendar_id__in=str(attendee.id)),
        "host": visible(host),
        "coworker": visible(coworker),
    }
    assert actual == {
        "attendee": ({explicit["id"]}, [1]),
        "reader": ({explicit["id"]}, [1]),
        "host": both,
        "coworker": ({str(imported.id)}, [1]),
    }
    # Access by another route should not bring the former identity or calendar attribution back.
    assert caller(host)("PUT", f"meetings/shares/{reader.id}/").status_code == 204
    rows = read_calendar(reader)["results"]
    [shared] = [row for row in rows if row["id"] == str(imported.id)]
    assert shared["shared_by"] == [str(host.id)]
    assert {"name": "Attendee", "id": None} in shared["attendees"]
    assert {"name": "Coworker", "id": str(coworker.id)} in shared["attendees"]


@pytest.mark.feature("meetings")
def test_even_the_host_cannot_change_an_imported_personal_meeting(workspace, make_user):
    owner = make_user("host@example.org")
    meeting = Meeting.objects.create(
        owner=owner,
        is_personal=True,
        title="Imported appointment",
        starts_at=START,
        ends_at=END,
        source_event="https://api.calendly.com/scheduled_events/calendar-personal",
    )
    [row] = read_calendar(owner)["results"]
    assert row["id"] == str(meeting.id)
    assert row["can_edit"] is False and row["source"] == "calendly"
    meeting_url = f"{CALENDAR}{meeting.id}/"
    for method, payload in (("PUT", appointment()), ("DELETE", None)):
        response = caller(owner)(method, meeting_url, payload)
        assert response.status_code in (403, 404, 409), response.content
    assert read_calendar(owner)["results"] == [row]


@pytest.mark.feature("meetings")
@pytest.mark.parametrize("imported", [False, True])
def test_shared_project_meeting_has_one_row_and_never_opens_the_project(workspace, make_user, imported):
    host = make_user("host@example.org", display_name="Host")
    attendee = make_user("attendee@example.org", display_name="Attendee")
    viewer = make_user("viewer@example.org", display_name="Viewer")
    project = make_project(workspace, "Private project", "CONF")
    give(host, "editor", {"project": project.id})
    with impersonate(host):
        issue = Issue.objects.create(
            name="PRIVATE-PROJECT-TITLE", description_html="<p>PRIVATE-PROJECT-NOTES</p>", project=project
        )
    meeting = Meeting.objects.create(
        issue=issue,
        owner=host if imported else None,
        title="Client briefing",
        starts_at=START,
        ends_at=END,
        place=PLACE,
        join_url=JOIN,
        source_event="https://api.calendly.com/scheduled_events/calendar-project" if imported else None,
        people=[
            {"name": "Attendee", "email": attendee.email, "user_id": str(attendee.id)},
            {
                "name": "External guest",
                "email": "private-address@example.org",
                "user_id": None,
                "answers": [{"question": "Topic", "answer": "PRIVATE-CALENDLY-ANSWER"}],
            },
        ],
    )
    id_ = str(meeting.id)
    assert read_calendar(viewer)["results"] == []
    assert read_calendar(host)["results"][0]["item_key"] == f"{project.identifier}-{issue.sequence_id}"

    for user in (attendee, viewer):
        assert caller(host)("PUT", f"meetings/shares/{user.id}/").status_code == 204
        assert not access.can_open(user.id, issue.id)
        assert caller(user)("POST", "meetings/read/", {"ids": [str(issue.id)]}).json() == {"meetings": {}}

        response = caller(user)("GET", calendar_url())
        assert response.status_code == 200, response.content
        [row] = response.json()["results"]
        assert row["id"] == id_
        assert row["title"] == meeting.title and row["join_url"] == JOIN
        assert row["item_key"] is None and row["can_edit"] is False
        assert row["shared_by"] == [str(host.id)]
        assert row["attending"] is (user == attendee)
        assert row["source"] == ("calendly" if imported else "manual")
        for hidden in (issue.name, "PRIVATE-PROJECT-NOTES", "PRIVATE-CALENDLY-ANSWER", "private-address@example.org"):
            assert hidden.encode() not in response.content


@pytest.mark.feature("meetings")
def test_calendar_range_includes_overlap_and_excludes_touching_boundaries(workspace, make_user):
    owner = make_user("host@example.org")
    yesterday = START - timedelta(hours=1)
    later = END + timedelta(hours=1)
    inside = [
        create_meeting(owner, appointment(starts=yesterday, ends=START + timedelta(minutes=20))),
        create_meeting(owner, appointment(starts=END - timedelta(minutes=20), ends=later)),
        create_meeting(owner, appointment(starts=yesterday, ends=later)),
    ]
    create_meeting(owner, appointment(starts=yesterday, ends=START))
    create_meeting(owner, appointment(starts=END, ends=later))

    assert {row["id"] for row in read_calendar(owner)["results"]} == {row["id"] for row in inside}
    accepted = caller(owner)("GET", calendar_url(START, START + timedelta(days=93)))
    assert accepted.status_code == 200, accepted.content


@pytest.mark.feature("meetings")
def test_calendar_rejects_invalid_ranges_and_naive_appointment_times(workspace, make_user):
    owner = make_user("host@example.org")
    naive_start = START.replace(tzinfo=None)
    for start, end in ((END, START), (START, START), (START, START + timedelta(days=94)), (naive_start, END)):
        response = caller(owner)("GET", calendar_url(start, end))
        assert response.status_code == 422, response.content
    for body in (appointment(starts=naive_start), appointment(ends=START)):
        response = caller(owner)("POST", CALENDAR, body)
        assert response.status_code == 422, response.content
    assert read_calendar(owner)["results"] == []


@pytest.mark.feature("meetings")
def test_people_search_and_sharing_use_active_coworkers(workspace, make_user):
    owner = make_user("owner@example.org", display_name="Casey Owner")
    active = make_user("active@example.org", display_name="Casey Active")
    inactive = make_user("inactive@example.org", display_name="Casey Former", is_active=False)
    bot = make_user("bot@example.org", display_name="Casey Bot", is_bot=True)
    make_user("unrelated@example.org", display_name="Jordan")
    people = caller(owner)("GET", "meetings/people/?q=casey")
    assert people.status_code == 200, people.content
    assert people.json()["results"] == [{"id": str(active.id), "name": "Casey Active"}]

    for user in (owner, inactive, bot):
        response = caller(owner)("PUT", f"meetings/shares/{user.id}/")
        assert response.status_code in (404, 422), response.content
    assert read_calendar(owner)["shared_with"] == []


@pytest.mark.feature("dashboards", "meetings")
def test_calendar_picker_lists_only_the_caller_and_active_direct_grants(workspace, make_user):
    viewer = make_user("viewer@example.org", display_name="Viewer")
    owner = make_user("owner@example.org", display_name="Owner")
    other = make_user("other@example.org", display_name="Other")
    assert caller(owner)("PUT", f"meetings/shares/{viewer.id}/").status_code == 204
    assert caller(other)("PUT", f"meetings/shares/{owner.id}/").status_code == 204

    directory = "meetings/people/?calendars=1"
    response = caller(viewer)("GET", directory)
    assert response.status_code == 200, response.content
    assert {p["id"]: p["name"] for p in response.json()["results"]} == {
        str(viewer.id): "Viewer",
        str(owner.id): "Owner",
    }

    User.objects.filter(pk=owner.id).update(is_active=False)
    response = caller(viewer)("GET", directory)
    assert response.status_code == 200, response.content
    assert response.json()["results"] == [{"id": str(viewer.id), "name": "Viewer"}]


@pytest.mark.feature("meetings")
def test_all_calendar_routes_require_authentication(client):
    uuid = uuid4()
    routes = {
        CALENDAR: ("GET", "POST"),
        f"{CALENDAR}{uuid}/": ("PUT", "DELETE"),
        "meetings/people/": ("GET",),
        f"meetings/shares/{uuid}/": ("PUT", "DELETE"),
        "meetings/calendly/": ("GET", "PUT", "DELETE"),
        "meetings/calendly/read-now/": ("POST",),
    }
    for path, methods in routes.items():
        for method in methods:
            response = client.generic(method, f"/api/pz/{path}")
            assert response.status_code == 401, (method, path, response.content)
