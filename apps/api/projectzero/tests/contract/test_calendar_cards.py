# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from projectzero.ins import cards, csv, drill
from projectzero.items.meeting_models import CalendarShare, Meeting

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards", "meetings")]

START = datetime(2027, 4, 6, 12, tzinfo=UTC)
REPORT = {"source": "meetings", "measures": [{"fn": "count"}, {"fn": "sum", "key": "meeting_hours"}]}


@pytest.fixture
def calendars(workspace, make_user):
    host = make_user("host@example.org")
    attendee = make_user("guest@example.org")
    manager = make_user("manager@example.org")

    def appointment(user, minutes, **details):
        return Meeting.objects.create(
            owner=user,
            is_personal=True,
            starts_at=START,
            ends_at=START + timedelta(minutes=minutes),
            title="Private briefing",
            join_url="https://private.example.org",
            **details,
        )

    appointment(host, 90, people=[{"user_id": str(attendee.id), "name": "Private attendee"}])
    appointment(host, 60, cancelled_at=START)
    appointment(attendee, 45)
    appointment(manager, 30)
    return host, attendee, manager


def test_meeting_totals_duplicate_paths_and_revocation(calendars):
    host, guest, manager = calendars
    grant = CalendarShare.objects.create(owner=host, viewer=manager)
    spec = REPORT | {"filters": {"calendar_id__in": str(host.id)}}
    assert cards.compute("number", spec, manager.id)["total"]["values"] == [1, "1.5"]
    assert cards.compute("number", spec, guest.id)["total"]["values"] == [0, None]
    CalendarShare.objects.create(owner=guest, viewer=manager)
    rows = cards.compute("number", REPORT, manager.id)
    assert rows["total"]["values"] == [3, "2.75"]
    assert b"Private" not in csv.render(rows, "en")
    assert cards.compute("number", REPORT, guest.id)["total"]["values"] == [2, "2.25"]
    filtered = REPORT | {"filters": {"calendar_id__in": f"{guest.id},{host.id}"}}
    assert cards.compute("number", filtered, manager.id)["total"]["values"] == [2, "2.25"]
    [visible] = drill.list_items("number", spec, manager.id)["results"]
    assert set(visible) == {"id", "kind", "starts_at", "ends_at"}
    grant.delete()
    assert cards.compute("number", spec, manager.id)["total"]["values"] == [0, None]
    assert not drill.list_items("number", spec, manager.id)["results"]


def test_calendar_filters_and_breakdowns(calendars):
    host, _, _ = calendars
    result = cards.compute("bar", REPORT | {"group_by": {"key": "meeting_origin"}}, host.id)
    assert [(row["key"], row["values"]) for row in result["groups"]] == [("manual", [1, "1.5"])]
    report = {"source": "meetings", "date_key": "starts_at"}
    assert cards.compute("calendar", report, host.id, month="2027-04")["total"]["values"] == [1]
    assert cards.compute("number", REPORT, host.id, {"starts_at__gte": "2027-04-08"})["total"]["values"] == [0, None]
    assert cards.compute("number", REPORT, host.id, {"starts_at__gte": "bad"})["error"]
    assert cards.compute("task_list", {"source": "meetings"}, host.id)["error"]
    bad = {"source": "meetings", "measures": [{"fn": "sum", "key": f"customproperty_{uuid4()}"}]}
    assert cards.compute("number", bad, host.id)["error"]
