# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (the fixtures of the connection tests are imported, and pytest passes them by name)

import json
from datetime import timedelta

import httpx
import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.items import calendar, meeting_upkeep, meetings
from projectzero.items.calendly import connection, reading
from projectzero.items.calendly_models import CalendlyLink
from projectzero.items.meeting_models import Meeting
from projectzero.org.workspace import system_owner
from projectzero.tests.contract.test_calendly_connection import (  # noqa: F401
    CALENDLY,
    HOST,
    JSON,
    TOKEN,
    admin,
    calendly,
    call,
)
from projectzero.tests.give import give
from projectzero.tests.office import make_project
from plane.db.models import Issue, IssueAssignee, Notification
from plane.settings.redis import redis_instance

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]

READ_NOW = f"{CALENDLY}read-now/"
INTRO, WORKSHOP, OTHER = (f"{HOST}/event_types/{code}" for code in ("INTRO1", "WORKSHOP2", "OTHER3"))
EVENTS = f"{HOST}/scheduled_events"
CHANGED_AT = "2026-12-01T10:00:00.000000Z"
INVITEE = {
    "status": "active",
    "name": "Lina",
    "email": "lina@example.org",
    "questions_and_answers": [{"question": "Topic", "answer": "Prices"}, {"question": "Phone", "answer": ""}],
    "text_reminder_number": "+966 50 MARKER 0000",
    "cancel_url": "https://calendly.com/cancellations/MARKER",
    "reschedule_url": "https://calendly.com/reschedulings/MARKER",
}


def listing(rows):
    return httpx.Response(200, json={"collection": rows, "pagination": {"next_page_token": None}})


def event(code, kind=INTRO, starts=None, hours=1, **more):
    starts = starts or timezone.now() + timedelta(days=2)
    return {
        "uri": f"{EVENTS}/{code}",
        "name": "Intro with Lina",
        "status": "active",
        "event_type": kind,
        "start_time": starts.isoformat(),
        "end_time": (starts + timedelta(hours=hours)).isoformat(),
        "updated_at": CHANGED_AT,
        "location": {"type": "zoom", "join_url": "https://zoom.us/j/123", "status": "pushed"},
        "event_memberships": [{"user_name": "Nour", "user_email": "Nour@Example.com"}],
        "event_guests": [{"email": "guest@example.org"}],
        "invitees_counter": {"active": 1, "total": 1},
    } | more


@pytest.fixture
def office(workspace, make_user, call, calendly):
    """Calendly is connected. Intro calls arrive in Sales, where Nour and Omar may add work items; workshops arrive in
    an archived project."""
    OrgSettings.get()
    OrgSettings.objects.update(timezone="Asia/Riyadh")
    assert call("PUT", CALENDLY, {"token": TOKEN}).status_code == 200
    sales, old = make_project(workspace, "Sales", "SAL"), make_project(workspace, "Old office", "OLD")
    old.archived_at = timezone.now()
    old.save(update_fields=["archived_at"])
    nour, omar = make_user("nour@example.com", first_name="Nour"), make_user("omar@example.com", first_name="Omar")
    for person in (nour, omar):
        give(person, "editor", {"project": sales.id})
    CalendlyLink.objects.create(event_type=INTRO, name="Intro call", project=sales)
    CalendlyLink.objects.create(event_type=WORKSHOP, name="Workshop", project=old)
    calendly.requests.clear()
    return {"sales": sales, "old": old, "nour": nour, "omar": omar}


def books(calendly, *events, invitees=(INVITEE,)):
    calendly.answers["/scheduled_events"] = listing(list(events))
    for each in events:
        calendly.answers[f"/scheduled_events/{each['uri'].rsplit('/', 1)[1]}/invitees"] = listing(list(invitees))


def invitee_calls(calendly):
    return [path for path in calendly.paths() if path.endswith("/invitees")]


def counts(**given):
    return dict.fromkeys(reading.COUNTS, 0) | given


def the_meeting():
    return Meeting.objects.select_related("issue").get()


@pytest.mark.feature("meetings")
def test_a_booking_of_a_linked_event_type_becomes_a_meeting(office, calendly):
    books(calendly, event("EV1"))
    assert reading.read() == counts(created=1)
    row = the_meeting()
    item = row.issue
    assert (item.project_id, item.name, item.type_id) == (
        office["sales"].id,
        "Intro with Lina",
        meetings.meeting_type().issue_type_id,
    )
    assert item.created_by_id == system_owner().id
    assert (item.start_date, item.target_date) == meetings.days(row.starts_at, row.ends_at)
    assert list(IssueAssignee.objects.filter(issue=item).values_list("assignee_id", flat=True)) == [office["nour"].id]
    assert (row.source_event, row.source_type, row.source_people) == (f"{EVENTS}/EV1", INTRO, 1)
    assert (row.place_kind, row.place, row.join_url, row.join_state) == ("online", "", "https://zoom.us/j/123", "")
    assert row.hosts == [{"name": "Nour", "user_id": str(office["nour"].id)}]
    assert row.people == [
        {
            "kind": "invitee",
            "name": "Lina",
            "email": "lina@example.org",
            "user_id": None,
            "answers": [{"question": "Topic", "answer": "Prices"}],
        },
        {"kind": "guest", "name": "guest@example.org", "email": "guest@example.org", "user_id": None},
    ]
    assert row.more_people == 0
    assert not Notification.objects.exists(), "a booking tells nobody"


@pytest.mark.feature("meetings")
def test_no_number_and_no_link_of_the_invitee_is_kept(office, calendly):
    books(calendly, event("EV1"))
    reading.read()
    assert "MARKER" not in json.dumps([the_meeting().people, the_meeting().hosts])
    assert "MARKER" not in json.dumps(list(Issue.all_objects.values("name", "description_html")))


@pytest.mark.feature("meetings")
def test_nothing_is_written_for_an_event_type_that_is_not_linked(office, calendly):
    books(calendly, event("EV1", kind=OTHER))
    assert reading.read() == counts()
    assert not Meeting.objects.exists()
    assert invitee_calls(calendly) == [], "its invitees are not asked for"
    assert "OTHER3" not in json.dumps(connection.status())


@pytest.mark.feature("meetings")
def test_a_booking_that_has_started_or_whose_project_is_archived_is_not_created(office, calendly):
    books(
        calendly,
        event("EV1", starts=timezone.now() - timedelta(minutes=5)),
        event("EV2", kind=WORKSHOP),
    )
    assert reading.read()["left"] == 2
    assert not Meeting.objects.exists()
    assert not Issue.all_objects.exists()


def test_the_rest_wait_for_the_next_reading(office, calendly, monkeypatch):
    monkeypatch.setattr(reading, "MOST_NEW", 2)
    books(calendly, event("EV1"), event("EV2"), event("EV3"))
    assert reading.read()["created"] == 2
    assert reading.read()["created"] == 1
    assert Meeting.objects.count() == 3


@pytest.mark.feature("meetings")
def test_one_booking_makes_one_meeting(office, calendly):
    books(calendly, event("EV1"))
    reading.read()
    assert reading.read() == counts(same=1)
    assert (Meeting.objects.count(), Issue.all_objects.count()) == (1, 1)


@pytest.mark.feature("meetings")
def test_time_place_and_hosts_follow_and_the_rest_is_ours(office, calendly):
    books(calendly, event("EV1"))
    reading.read()
    item = the_meeting().issue
    Issue.all_objects.filter(id=item.id).update(name="Prices with Lina")
    IssueAssignee.objects.filter(issue=item).delete()
    later = timezone.now() + timedelta(days=5)
    moved = event(
        "EV1",
        starts=later,
        location={"type": "physical", "location": "Room 4"},
        event_memberships=[{"user_name": "Omar", "user_email": "omar@example.com"}],
    )
    books(calendly, moved)
    calendly.requests.clear()
    assert reading.read()["changed"] == 1
    row = the_meeting()
    assert (row.starts_at, row.place_kind, row.place, row.join_url) == (
        later,
        "physical",
        "Room 4",
        "",
    )
    assert row.hosts == [{"name": "Omar", "user_id": str(office["omar"].id)}]
    item = Issue.all_objects.get(id=item.id)
    assert item.name == "Prices with Lina"
    assert (item.start_date, item.target_date) == meetings.days(row.starts_at, row.ends_at)
    assert list(IssueAssignee.objects.filter(issue=item).values_list("assignee_id", flat=True)) == [office["omar"].id]
    assert invitee_calls(calendly) == [], "Calendly said the invitees did not change"


def test_a_host_is_never_taken_off(office, calendly):
    books(calendly, event("EV1"))
    reading.read()
    books(calendly, event("EV1", event_memberships=[{"user_name": "Omar", "user_email": "omar@example.com"}]))
    reading.read()
    assigned = IssueAssignee.objects.filter(issue=the_meeting().issue).values_list("assignee_id", flat=True)
    assert set(assigned) == {office["nour"].id, office["omar"].id}


def test_a_host_who_may_not_add_work_items_is_named_and_not_assigned(office, calendly, make_user):
    stranger = make_user("sami@example.com", first_name="Sami")
    books(calendly, event("EV1", event_memberships=[{"user_name": "Sami", "user_email": "sami@example.com"}]))
    reading.read()
    row = the_meeting()
    assert row.hosts == [{"name": "Sami", "user_id": str(stranger.id)}]
    assert not IssueAssignee.objects.filter(issue=row.issue).exists()


@pytest.mark.feature("meetings")
def test_an_in_place_host_change_revokes_calendar_ownership(office, calendly):
    books(calendly, event("EV1"))
    reading.read()
    first = the_meeting()
    Meeting.objects.filter(pk=first.pk).update(owner=office["nour"])
    reassigned = event(
        "EV1",
        event_memberships=[{"user_name": "Omar", "user_email": office["omar"].email}],
        location={"type": "zoom", "join_url": "https://zoom.us/j/456"},
    )
    books(calendly, reassigned)
    assert reading.read() == counts(changed=1)
    assert not calendar.on_calendars([office["nour"].id]).exists()
    assert calendar.on_calendars([office["omar"].id]).get().join_url == "https://zoom.us/j/456"


def test_the_invitees_are_read_again_when_calendly_says_they_changed(office, calendly):
    books(calendly, event("EV1"))
    reading.read()
    omar = INVITEE | {"name": "Omar", "email": "omar@example.com", "questions_and_answers": []}
    books(
        calendly,
        event("EV1", updated_at="2026-12-02T10:00:00Z", invitees_counter={"active": 2}),
        invitees=[INVITEE, omar],
    )
    calendly.requests.clear()
    assert reading.read()["changed"] == 1
    assert len(invitee_calls(calendly)) == 1
    assert [(person["name"], person["user_id"]) for person in the_meeting().people] == [
        ("Lina", None),
        ("Omar", str(office["omar"].id)),
        ("guest@example.org", None),
    ]


@pytest.mark.feature("meetings")
def test_a_deleted_item_is_not_made_again(office, calendly):
    books(calendly, event("EV1"))
    reading.read()
    Issue.all_objects.update(deleted_at=timezone.now())
    books(calendly, event("EV1", location={"type": "physical", "location": "Room 9"}))
    assert reading.read()["same"] == 1
    assert Issue.all_objects.count() == 1
    assert the_meeting().place == ""


@pytest.mark.parametrize(
    ("location", "kept"),
    [
        ({"type": "zoom", "status": "processing"}, ("online", "", "", "pending")),
        ({"type": "google_conference", "status": "failed", "join_url": "x"}, ("online", "", "", "failed")),
        ({"type": "zoom", "join_url": "javascript:alert(1)"}, ("online", "", "", "")),
        ({"type": "outbound_call", "location": "+966 50 MARKER"}, ("phone", "", "", "")),
        ({"type": "ask_invitee", "location": "+966 50 MARKER"}, ("other", "", "", "")),
        ({"type": "custom", "location": "  The café\non the corner "}, ("other", "The café on the corner", "", "")),
    ],
)
def test_each_kind_of_place(office, calendly, location, kept):
    books(calendly, event("EV1", location=location))
    reading.read()
    row = the_meeting()
    assert (row.place_kind, row.place, row.join_url, row.join_state) == kept


@pytest.mark.feature("meetings")
def test_a_refused_token_stops_the_reading(office, calendly):
    calendly.answers["/scheduled_events"] = httpx.Response(401, json={"title": "Unauthenticated"})
    assert reading.read() == {"problem": "token_refused"}
    assert connection.status()["state"] == "refused"
    calendly.requests.clear()
    assert reading.read() is None
    assert calendly.requests == []


@pytest.mark.feature("meetings")
def test_a_failure_lasts_from_its_first_reading_until_a_good_one(office, calendly):
    calendly.answers["/scheduled_events"] = httpx.Response(500)
    first = timezone.now()
    reading.read(first)
    reading.read(first + timedelta(minutes=15))
    status = connection.status()
    assert (status["state"], status["problem"], status["failing_since"]) == ("failing", "no_answer", first.isoformat())
    books(calendly)
    reading.read(first + timedelta(minutes=30))
    status = connection.status()
    assert (status["state"], "failing_since" in status, "problem" in status) == ("ok", False, False)
    assert status["counts"] == counts()


def test_a_second_reading_ends_at_once(office, calendly):
    books(calendly, event("EV1"))
    redis_instance().set(reading.LOCK, "1", ex=60)
    try:
        assert reading.read() is None
    finally:
        redis_instance().delete(reading.LOCK)
    assert calendly.requests == []
    assert reading.read()["created"] == 1


def test_nothing_is_read_before_calendly_is_connected(workspace, calendly):
    assert reading.read() is None
    assert calendly.requests == []


@pytest.mark.feature("meetings")
def test_a_meeting_follows_calendly_while_its_link_and_the_connection_last(office, calendly, call):
    books(calendly, event("EV1"))
    reading.read()
    row = the_meeting()
    browser = Client()
    browser.force_login(office["nour"])

    def shown():
        answer = browser.post("/api/pz/meetings/read/", {"ids": [str(row.issue_id)]}, **JSON)
        return answer.json()["meetings"][str(row.issue_id)]

    assert (shown()["source"], shown()["set_in_calendly"], shown()["join_state"]) == ("calendly", True, "")
    changed = browser.put(f"/api/pz/items/{row.issue_id}/meeting/", {}, **JSON)
    assert (changed.status_code, changed.json()["code"]) == (409, "set_in_calendly")
    assert call("GET", "/api/pz/settings/meetings/").json()["calendly"]["following"] == 1

    CalendlyLink.objects.filter(event_type=INTRO).delete()
    assert (shown()["source"], shown()["set_in_calendly"]) == ("calendly", False)
    assert call("GET", "/api/pz/settings/meetings/").json()["calendly"]["following"] == 0
    before = shown()
    changed = browser.put(f"/api/pz/items/{row.issue_id}/meeting/", {"place": "Room 2"}, **JSON)
    assert changed.status_code == 200
    after = shown()
    assert after["place"] == "Room 2"
    for key in ("starts_at", "ends_at", "people", "join_url"):
        assert after[key] == before[key]
    assert the_meeting().source_event == row.source_event


class TestReadNow:
    def test_it_queues_the_reading(self, office, call):
        assert call("POST", READ_NOW).status_code == 202
        assert call("POST", READ_NOW).status_code == 202, "the job that waits is the one that runs"
        assert list(Job.objects.values_list("kind", flat=True)) == ["meetings.tick"]

    def test_not_within_a_minute_of_a_reading(self, office, calendly, call):
        books(calendly)
        reading.read()
        answer = call("POST", READ_NOW)
        assert (answer.status_code, answer.json()["code"]) == (429, "too_soon")
        assert answer.json()["message"] == "Calendly was read less than a minute ago."
        assert not Job.objects.exists()

    def test_not_before_calendly_is_connected(self, call):
        answer = call("POST", READ_NOW)
        assert (answer.status_code, answer.json()["code"]) == (409, "calendly_not_connected")

    def test_only_who_manages_meetings(self, office):
        browser = Client()
        browser.force_login(office["nour"])
        assert browser.post(READ_NOW, "", **JSON).status_code == 403
        assert not Job.objects.exists()


def test_the_job_reads_calendly_after_the_upkeep(office, calendly):
    books(calendly, event("EV1"))
    job_id = meeting_upkeep.queue()
    Job.objects.filter(id=job_id).update(run_at=timezone.now())
    assert jobs.run_job(job_id) is True
    assert Meeting.objects.count() == 1
    assert "lina" not in json.dumps(Job.objects.get(id=job_id).payload).lower()


def notices(person):
    rows = Notification.objects.filter(receiver=person).order_by("created_at")
    return [(row.data["pz"]["kind"], row.data["pz"]["title"]) for row in rows]


@pytest.mark.feature("meetings")
def test_a_refusal_tells_who_manages_meetings_once_for_each_token(office, calendly, call, admin):
    calendly.answers["/scheduled_events"] = httpx.Response(401, json={"title": "Unauthenticated"})
    reading.read()
    reading.read()
    told = [("meetings.calendly_refused", "Calendly refused the token.")]
    assert notices(admin) == told
    assert notices(office["nour"]) == [], "only who manages Meetings"
    [row] = Notification.objects.filter(receiver=admin)
    assert row.data["pz"]["open"] == {"type": "settings", "page": "connected-apps/calendly"}
    assert TOKEN not in json.dumps(row.data)

    del calendly.answers["/scheduled_events"]
    assert call("PUT", CALENDLY, {"token": TOKEN}).status_code == 200
    calendly.answers["/scheduled_events"] = httpx.Response(401, json={"title": "Unauthenticated"})
    reading.read()
    assert notices(admin) == told * 2, "a new token that is refused again is told again"


@pytest.mark.feature("meetings")
def test_a_failure_tells_them_once_after_an_hour(office, calendly, admin):
    first = timezone.now()
    calendly.answers["/scheduled_events"] = httpx.Response(500)
    for minutes in (0, 15, 45):
        reading.read(first + timedelta(minutes=minutes))
    assert notices(admin) == []
    for minutes in (60, 75, 90):
        reading.read(first + timedelta(minutes=minutes))
    told = [("meetings.calendly_failing", "Calendly has not answered for an hour.")]
    assert notices(admin) == told
    assert connection.status()["told"] == "meetings.calendly_failing"

    books(calendly)
    reading.read(first + timedelta(minutes=105))
    assert "told" not in connection.status()
    calendly.answers["/scheduled_events"] = httpx.Response(500)
    for minutes in (120, 150, 180):
        reading.read(first + timedelta(minutes=minutes))
    assert notices(admin) == told * 2, "a good reading ends the failure, and the next one is told again"


@pytest.mark.parametrize("change", ["disconnect", "unlink", "relink", "archive", "replace"])
def test_stale_invitees_cannot_create_in_a_former_destination(office, calendly, admin, workspace, change):
    books(calendly, event("EV1"))

    def change_destination(request):
        if change == "disconnect":
            connection.disconnect(admin)
        elif change == "unlink":
            CalendlyLink.objects.filter(event_type=INTRO).delete()
        elif change == "relink":
            new = make_project(workspace, "Support", "SUP")
            CalendlyLink.objects.filter(event_type=INTRO).update(project=new)
        elif change == "archive":
            office["sales"].archived_at = timezone.now()
            office["sales"].save(update_fields=["archived_at"])
        else:
            connection.connect(admin, "new-credential")
        return listing([INVITEE])

    calendly.answers["/scheduled_events/EV1/invitees"] = change_destination
    reading.read()
    assert "/scheduled_events/EV1/invitees" in calendly.paths()
    assert not Meeting.objects.exists()
    assert not Issue.all_objects.exists()
    if change == "relink":
        books(calendly, event("EV1"))
        assert reading.read() == counts(created=1)
        assert the_meeting().issue.project.identifier == "SUP"


@pytest.mark.parametrize("result", [200, 401, 500])
def test_old_response_cannot_change_replacement_health(office, calendly, admin, result):
    def replace(request):
        del calendly.answers["/scheduled_events"]
        connection.connect(admin, "replacement")
        return listing([]) if result == 200 else httpx.Response(result)

    calendly.answers["/scheduled_events"] = replace
    reading.read()
    shown = connection.shown()["calendly"]
    assert shown["state"] == "ok" and shown["status"] == {}
    assert notices(admin) == []
    assert reading.read() == counts()


def test_unlink_during_attendee_fetch_preserves_the_existing_meeting(office, calendly):
    books(calendly, event("EV1"))
    reading.read()
    before = the_meeting()
    books(calendly, event("EV1", updated_at="2027-03-02T09:00:00Z", name="Not linked"))

    def unlink(request):
        CalendlyLink.objects.filter(event_type=INTRO).delete()
        return listing([])

    calendly.answers["/scheduled_events/EV1/invitees"] = unlink
    reading.read()
    after = the_meeting()
    assert after.title == before.title and after.people == before.people
