# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (the fixtures of the reading tests are imported, and pytest passes them by name)

"""After a Meeting that follows Calendly ended, the host's no-show marks are read, never who was marked."""

import json
from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.items import meeting_ended
from projectzero.items.calendly import reading
from projectzero.items.calendly_models import CalendlyLink
from projectzero.items.meeting_models import Meeting
from projectzero.tests.contract.test_calendly_connection import admin, calendly, call  # noqa: F401
from projectzero.tests.contract.test_calendly_reading import (  # noqa: F401
    INVITEE,
    books,
    counts,
    event,
    invitee_calls,
    listing,
    office,
    the_meeting,
)
from plane.db.models import Issue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]

MARKED = {"no_show": {"uri": "https://api.calendly.com/invitee_no_shows/NS1", "created_at": "2026-12-03T10:00:00Z"}}
OMAR = INVITEE | {"name": "Omar", "email": "omar@example.org"}


@pytest.fixture
def booked(office, calendly):
    """Lina's intro call, read once and then over: Calendly lists it no more."""
    books(calendly, event("EV1"))
    reading.read()
    calendly.answers["/scheduled_events"] = listing([])
    calendly.requests.clear()
    return the_meeting()


def marks(calendly, *invitees):
    calendly.answers["/scheduled_events/EV1/invitees"] = listing(list(invitees))


def after(row, **gone):
    return row.ends_at + timedelta(**gone)


@pytest.mark.parametrize(
    ("invitees", "found"),
    [
        ([INVITEE | MARKED], "all"),
        ([INVITEE | MARKED, OMAR | MARKED], "all"),
        ([INVITEE | MARKED, OMAR], "some"),
        ([INVITEE], ""),
        ([], ""),
    ],
)
def test_the_marks_are_read_after_the_end(booked, calendly, invitees, found):
    marks(calendly, *invitees)
    now = after(booked, minutes=10)
    assert reading.read(now) == counts(ended=1)
    row = the_meeting()
    assert (row.no_show, row.no_show_read_at) == (found, now)
    assert row.people == booked.people, "the participants stay as they were"
    assert "NS1" not in json.dumps(list(Meeting.objects.values()), default=str)


def test_they_are_read_after_the_end_and_a_day_later_and_then_no_more(booked, calendly):
    marks(calendly, INVITEE)
    for gone, read in [
        (timedelta(minutes=10), True),
        (timedelta(hours=2), False),
        (timedelta(days=1, minutes=10), True),
        (timedelta(days=2), False),
    ]:
        calendly.requests.clear()
        assert reading.read(booked.ends_at + gone)["ended"] == int(read)
        assert len(invitee_calls(calendly)) == int(read)
    marks(calendly, INVITEE | MARKED)
    assert the_meeting().no_show == ""


def test_a_mark_made_on_the_next_day_is_found(booked, calendly):
    marks(calendly, INVITEE)
    reading.read(after(booked, minutes=10))
    marks(calendly, INVITEE | MARKED)
    reading.read(after(booked, days=1, minutes=10))
    assert the_meeting().no_show == "all"


def test_not_before_the_end_and_not_after_three_days(booked, calendly):
    marks(calendly, INVITEE | MARKED)
    assert reading.read(after(booked, minutes=-10))["ended"] == 0
    assert reading.read(after(booked, days=3, minutes=1))["ended"] == 0
    assert invitee_calls(calendly) == []


def test_not_for_a_closed_cancelled_or_unlinked_meeting(booked, calendly, office):
    marks(calendly, INVITEE | MARKED)
    now = after(booked, minutes=10)
    Issue.objects.filter(id=booked.issue_id).update(state=office["sales"].states["completed"])
    assert reading.read(now)["ended"] == 0
    Issue.objects.filter(id=booked.issue_id).update(state=office["sales"].states["started"])
    Meeting.objects.filter(id=booked.id).update(cancelled_at=timezone.now())
    assert reading.read(now)["ended"] == 0
    Meeting.objects.filter(id=booked.id).update(cancelled_at=None)
    CalendlyLink.objects.all().delete()
    assert reading.read(now)["ended"] == 0
    assert invitee_calls(calendly) == []


def test_the_question_carries_the_hint(booked, calendly, office):
    marks(calendly, INVITEE | MARKED)
    now = after(booked, minutes=10)
    reading.read(now)
    [asked] = meeting_ended.asked(office["nour"], now)["meetings"]
    assert (asked["item_id"], asked["no_show"]) == (booked.issue_id, "all")
