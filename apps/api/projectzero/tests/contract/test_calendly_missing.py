# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (the fixtures of the reading tests are imported, and pytest passes them by name)

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from django.test import Client
from django.utils import timezone

from projectzero.items import calendar, meeting_upkeep, meetings
from projectzero.items.calendly import reading
from projectzero.items.meeting_models import Meeting
from projectzero.tests.contract.test_calendly_connection import admin, calendly, call  # noqa: F401
from projectzero.tests.contract.test_calendly_reading import (  # noqa: F401
    EVENTS,
    INVITEE,
    JSON,
    books,
    counts,
    event,
    listing,
    office,
    the_meeting,
)
from plane.db.models import Issue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]

AT = datetime(2026, 12, 3, 9, 30, tzinfo=UTC)


def cancelled(code, by="invitee", reason="Something came up", **more):
    """What Calendly answers for one meeting that was cancelled."""
    resource = event(code, status="canceled", **more) | {
        "cancellation": {"canceled_by": "Lina", "reason": reason, "canceler_type": by, "created_at": AT.isoformat()}
    }
    return httpx.Response(200, json={"resource": resource})


def rescheduled(calendly, old, new):
    """Lina moved her booking `old` to `new`: Calendly cancelled the one and made the other."""
    calendly.answers[f"/scheduled_events/{old}"] = cancelled(old, reason="Rescheduled")
    moved = INVITEE | {
        "status": "canceled",
        "rescheduled": True,
        "new_invitee": f"{EVENTS}/{new}/invitees/INVITEE2",
    }
    calendly.answers[f"/scheduled_events/{old}/invitees"] = listing([moved])


@pytest.fixture
def booked(office, calendly):
    """Lina's intro call, read once."""
    books(calendly, event("EV1"))
    reading.read()
    return the_meeting()


def shown(person, row):
    browser = Client()
    browser.force_login(person)
    answer = browser.post("/api/pz/meetings/read/", {"ids": [str(row.issue_id)]}, **JSON)
    return answer.json()["meetings"][str(row.issue_id)]


@pytest.mark.feature("meetings")
def test_a_moved_booking_moves_its_meeting(office, calendly, booked):
    later = timezone.now() + timedelta(days=9)
    books(calendly, event("EV2", starts=later, location={"type": "physical", "location": "Room 4"}))
    rescheduled(calendly, "EV1", "EV2")
    assert reading.read() == counts(moved=1, same=1)
    row = the_meeting()
    assert (row.id, row.issue_id, row.source_event) == (booked.id, booked.issue_id, f"{EVENTS}/EV2")
    assert (row.starts_at, row.moved_from, row.moved_at) == (later, booked.starts_at, AT)
    assert (row.place_kind, row.place, row.cancelled_at) == ("physical", "Room 4", None)
    assert Issue.all_objects.count() == 1
    item = Issue.all_objects.get(id=row.issue_id)
    assert (item.start_date, item.target_date) == meetings.days(row.starts_at, row.ends_at)
    assert shown(office["nour"], row)["moved"] == {
        "at": AT.isoformat().replace("+00:00", "Z"),
        "from": booked.starts_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
    }
    assert reading.read() == counts(same=1), "the next reading finds it in the list"


@pytest.mark.feature("meetings")
def test_a_booking_moved_beyond_the_window_keeps_following(office, calendly, booked):
    far = timezone.now() + timedelta(days=90)
    books(calendly)
    rescheduled(calendly, "EV1", "EV2")
    calendly.answers["/scheduled_events/EV2"] = httpx.Response(200, json={"resource": event("EV2", starts=far)})
    calendly.answers["/scheduled_events/EV2/invitees"] = listing([INVITEE])
    assert reading.read() == counts(moved=1)
    row = the_meeting()
    assert (row.source_event, row.starts_at) == (f"{EVENTS}/EV2", far)
    calendly.requests.clear()
    assert reading.read() == counts()
    assert [path for path in calendly.paths() if path != "/scheduled_events"] == [], "it waits until it comes closer"


@pytest.mark.feature("meetings")
def test_a_cancelled_booking_cancels_its_meeting(office, calendly, booked):
    books(calendly)
    calendly.answers["/scheduled_events/EV1"] = cancelled("EV1", by="host", reason="  I am ill\ttoday ")
    calendly.answers["/scheduled_events/EV1/invitees"] = listing([INVITEE | {"status": "canceled"}])
    assert reading.read() == counts(cancelled=1)
    row = the_meeting()
    assert (row.cancelled_at, row.cancelled_by, row.cancel_reason) == (AT, "host", "I am ill today")
    item = Issue.all_objects.select_related("state").get(id=row.issue_id)
    assert item.state_id == office["sales"].states["cancelled"].id
    assert shown(office["nour"], row)["cancelled"] == {
        "at": AT.isoformat().replace("+00:00", "Z"),
        "by": "host",
        "reason": "I am ill today",
    }
    assert "Lina" not in str(Meeting.objects.values("cancel_reason", "cancelled_by").get()), "never who, by name"
    calendly.requests.clear()
    assert reading.read() == counts()
    assert calendly.paths() == ["/scheduled_events"], "a cancelled Meeting is not asked about again"


@pytest.mark.feature("meetings")
def test_a_status_set_by_hand_stays(office, calendly, booked):
    done = office["sales"].states["completed"]
    Issue.all_objects.filter(id=booked.issue_id).update(state=done)
    books(calendly)
    calendly.answers["/scheduled_events/EV1"] = cancelled("EV1")
    calendly.answers["/scheduled_events/EV1/invitees"] = listing([])
    assert reading.read() == counts(cancelled=1)
    assert Issue.all_objects.get(id=booked.issue_id).state_id == done.id
    assert the_meeting().cancelled_by == "invitee"


@pytest.mark.feature("meetings")
def test_a_deleted_meeting_stays_deleted_when_its_booking_moves(office, calendly, booked):
    Issue.all_objects.filter(id=booked.issue_id).update(deleted_at=timezone.now())
    books(calendly, event("EV2", starts=timezone.now() + timedelta(days=4)))
    rescheduled(calendly, "EV1", "EV2")
    assert reading.read() == counts(moved=1, same=1)
    assert Issue.all_objects.count() == 1
    assert Issue.objects.count() == 0
    assert the_meeting().source_event == f"{EVENTS}/EV2"


@pytest.mark.feature("meetings")
def test_cancelling_a_deleted_booking_does_not_restore_private_fields(office, calendly, booked):
    Issue.all_objects.filter(id=booked.issue_id).update(deleted_at=timezone.now())
    assert meeting_upkeep.upkeep()["deleted"] == 1
    books(calendly)
    calendly.answers["/scheduled_events/EV1"] = cancelled("EV1", reason="Private details")
    calendly.answers["/scheduled_events/EV1/invitees"] = listing([])
    assert reading.read() == counts(cancelled=1)
    row = the_meeting()
    assert row.cancelled_at == AT
    assert row.cancel_reason == ""
    assert row.title == ""
    assert (row.people, row.hosts, row.place, row.join_url) == ([], [], "", "")
    assert meeting_upkeep.upkeep()["deleted"] == 0


def test_while_missing_meetings_wait_nothing_new_is_created(office, calendly, booked, monkeypatch):
    books(calendly, event("EV2", starts=timezone.now() + timedelta(days=4)))
    rescheduled(calendly, "EV1", "EV2")
    monkeypatch.setattr(reading, "MOST_MISSING", 0)
    assert reading.read() == counts(waiting=1)
    assert Meeting.objects.count() == 1
    monkeypatch.setattr(reading, "MOST_MISSING", 50)
    assert reading.read() == counts(moved=1, same=1)
    assert (Meeting.objects.count(), Issue.all_objects.count()) == (1, 1)


def test_a_booking_that_calendly_still_has_is_left_as_it_is(office, calendly, booked):
    books(calendly)
    calendly.answers["/scheduled_events/EV1"] = httpx.Response(200, json={"resource": event("EV1")})
    assert reading.read() == counts(same=1)
    row = the_meeting()
    assert (row.cancelled_at, row.moved_at, row.source_event) == (None, None, f"{EVENTS}/EV1")


def test_a_booking_whose_new_one_has_its_own_meeting_ends_as_cancelled(office, calendly, booked):
    """Read the other way round: the new booking was made a Meeting before the old one was missed."""
    far = timezone.now() + timedelta(days=90)
    Meeting.objects.create(
        starts_at=far, ends_at=far + timedelta(hours=1), source_event=f"{EVENTS}/EV2", source_type=booked.source_type
    )
    books(calendly)
    rescheduled(calendly, "EV1", "EV2")
    calendly.answers["/scheduled_events/EV2"] = httpx.Response(200, json={"resource": event("EV2")})
    calendly.answers["/scheduled_events/EV2/invitees"] = listing([INVITEE])
    assert reading.read() == counts(cancelled=1)
    assert Meeting.objects.get(id=booked.id).cancel_reason == "Rescheduled"


@pytest.mark.parametrize("hops", [2, 5, 6])
def test_a_chain_of_moves_resumes_at_five_without_creating_a_duplicate(office, calendly, booked, hops):
    later = timezone.now() + timedelta(days=8)
    books(calendly, event(f"EV{hops + 1}", starts=later))
    for index in range(1, hops + 1):
        rescheduled(calendly, f"EV{index}", f"EV{index + 1}")
    if hops > 5:
        assert reading.read() == counts(waiting=2)
        checkpoint = the_meeting()
        assert checkpoint.pk == booked.pk and checkpoint.starts_at == booked.starts_at
        assert checkpoint.source_event == f"{EVENTS}/EV6" and checkpoint.cancelled_at is None
    assert reading.read() == counts(moved=1, same=1)
    row = the_meeting()
    assert (row.id, row.issue_id, row.starts_at, row.moved_from) == (
        booked.id,
        booked.issue_id,
        later,
        booked.starts_at,
    )
    assert row.source_event == f"{EVENTS}/EV{hops + 1}"
    assert Issue.all_objects.count() == 1


def test_a_move_cycle_preserves_the_current_booking(office, calendly, booked):
    books(calendly)
    rescheduled(calendly, "EV1", "EV2")
    rescheduled(calendly, "EV2", "EV1")
    assert reading.read() == {"problem": "no_answer"}
    row = the_meeting()
    assert (row.pk, row.source_event, row.cancelled_at) == (booked.pk, booked.source_event, None)


def test_a_move_followed_by_a_cancellation_uses_the_last_reason(office, calendly, booked):
    books(calendly)
    rescheduled(calendly, "EV1", "EV2")
    calendly.answers["/scheduled_events/EV2"] = cancelled("EV2", reason="Unable to join")
    calendly.answers["/scheduled_events/EV2/invitees"] = listing([])
    assert reading.read() == counts(cancelled=1)
    assert the_meeting().cancel_reason == "Unable to join"


@pytest.mark.feature("meetings")
def test_a_far_move_replaces_calendar_readers_before_exposing_the_new_link(office, calendly, make_user):
    former = make_user("former@example.org", first_name="Former")
    guest = make_user("new@example.org", first_name="New")
    viewer = make_user("reader@example.org", first_name="Reader")
    calendar.set_share(former.id, viewer.id, True)
    books(calendly, event("EV1"), invitees=[INVITEE | {"email": former.email}])
    reading.read()
    first = the_meeting()
    Meeting.objects.filter(pk=first.pk).update(owner=office["nour"])
    far = timezone.now() + timedelta(days=90)
    new = event(
        "EV2",
        starts=far,
        location={"type": "zoom", "join_url": "https://zoom.us/j/456"},
        event_memberships=[{"user_email": office["omar"].email, "user_name": "Omar"}],
    )
    books(calendly)
    rescheduled(calendly, "EV1", "EV2")
    calendly.answers["/scheduled_events/EV2"] = httpx.Response(200, json={"resource": new})
    calendly.answers["/scheduled_events/EV2/invitees"] = httpx.Response(500)
    assert reading.read() == {"problem": "no_answer"}
    assert the_meeting().join_url == first.join_url
    assert calendar.on_calendars([former.id]).filter(pk=first.pk).exists()

    calendly.answers["/scheduled_events/EV2/invitees"] = listing([INVITEE | {"email": guest.email}])
    assert reading.read() == counts(moved=1)
    after = the_meeting()
    assert after.pk == first.pk and after.issue_id == first.issue_id
    assert after.join_url == "https://zoom.us/j/456"
    assert not calendar.on_calendars([former.id, office["nour"].id]).exists()
    assert calendar.directory(viewer, far - timedelta(days=1), far + timedelta(days=1))["results"] == []
    for member in (office["omar"], guest):
        assert calendar.on_calendars([member.id]).get().pk == first.pk
