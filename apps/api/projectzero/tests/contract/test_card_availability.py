# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from projectzero.core.calendar_models import Calendar, Holiday
from projectzero.core.models import OrgSettings
from projectzero.ins import cards, csv, drill, source_availability
from projectzero.items.meeting_models import CalendarShare, Meeting
from projectzero.tests.give import give, take
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards", "meetings")]

MONDAY = date(2027, 1, 11)
ZONE = ZoneInfo("Asia/Riyadh")
REPORT = {
    "source": "availability",
    "measures": [{"fn": "sum", "key": key} for key in ("booked_hours", "free_hours")],
}
GROUPED = REPORT | {"group_by": {"key": "calendar_id"}}


@pytest.fixture
def work_week(monkeypatch):
    # In Riyadh it is already Monday, but it is still Sunday in UTC.
    now = datetime(2027, 1, 10, 21, 30, tzinfo=UTC)
    monkeypatch.setattr(source_availability.timezone, "now", lambda: now)
    week = [
        [["09:00", "12:00"], ["13:00", "17:00"]],
        [["09:00", "17:00"]],
        [["09:00", "17:00"]],
        [],
        [],
        [],
        [["09:00", "17:00"]],
    ]
    working = Calendar.objects.create(name_en="Work week", week=week, timezone="UTC")
    Holiday.objects.create(calendar=working, on_date=date(2027, 1, 13), name_en="Day off")
    settings = OrgSettings.get()
    settings.timezone, settings.week_starts, settings.default_calendar = ZONE.key, 0, working
    settings.save(update_fields=["timezone", "week_starts", "default_calendar"])


def appointment(owner, day_offset, start, hours, **fields):
    begins = datetime.combine(MONDAY + timedelta(days=day_offset), start, ZONE)
    return Meeting.objects.create(
        owner=owner,
        is_personal=True,
        title="Private meeting title",
        join_url="https://private.example.org/join",
        starts_at=begins,
        ends_at=begins + timedelta(hours=hours),
        **fields,
    )


def at(hour, minute=0):
    return datetime(2027, 1, 11, hour, minute).time()


def test_org_week_uses_local_time_holidays_and_the_union_of_working_overlaps(workspace, make_user, work_week):
    viewer = make_user("viewer@example.org")
    appointment(viewer, -1, at(9), 8)
    appointment(viewer, 0, at(8), 2)
    appointment(viewer, 0, at(9, 30), 4.5)
    appointment(viewer, 0, at(13, 30), 1.5)
    appointment(viewer, 1, at(8), 2)
    appointment(viewer, 1, at(14), 2, cancelled_at=datetime(2027, 1, 11, tzinfo=UTC))
    appointment(viewer, 2, at(9), 8)
    appointment(viewer, 7, at(9), 8)

    assert source_availability.period() == (MONDAY, date(2027, 1, 17))
    result = cards.compute("table", GROUPED, viewer.id)
    assert result["error"] is None
    assert result["total"]["values"] == ["6", "17"]
    assert [(row["key"], row["values"]) for row in result["groups"]] == [(str(viewer.id), ["6", "17"])]
    rendered = csv.render(result, "en")
    assert b"Private meeting title" not in rendered
    assert b"private.example.org" not in rendered


def test_direct_calendar_grants_tasks_privacy_and_revocation(workspace, make_user, work_week):
    viewer = make_user("viewer@example.org")
    host = make_user("host@example.org")
    outsider = make_user("outsider@example.org")
    visible = Project.objects.create(name="Shared project", identifier="VISIBLE", workspace=workspace, network=0)
    hidden = Project.objects.create(name="Hidden project", identifier="HIDDEN", workspace=workspace, network=0)
    visible_grant = give(viewer, "reader", {"project": visible.id})
    for project in (visible, hidden):
        give(host, "editor", {"project": project.id})
        state = State.objects.create(name="Started", project=project, group="started", color="#60646C")
        task = Issue.objects.create(name="Assigned task", project=project, state=state)
        IssueAssignee.objects.create(assignee=host, issue=task, project=project)
    completed_state = State.objects.create(name="Finished", project=visible, group="completed", color="#60646C")
    completed = Issue.objects.create(name="Finished task", project=visible, state=completed_state)
    IssueAssignee.objects.create(assignee=host, issue=completed, project=visible)
    project_meeting = Issue.objects.create(name="Deleted project meeting", project=visible, state=completed_state)
    Meeting.objects.create(
        issue=project_meeting,
        owner=host,
        starts_at=datetime.combine(MONDAY, at(15), ZONE),
        ends_at=datetime.combine(MONDAY, at(16), ZONE),
    )
    project_meeting.delete()
    appointment(None, 0, at(14), 1, hosts=[{"user_id": str(host.id)}])

    # Match the verified account address, including case folding. Ignore an invitation with an old address.
    guest = {"user_id": str(host.id), "name": "Private attendee", "answers": [{"answer": "Private answer"}]}
    appointment(outsider, 0, at(9), 1, people=[guest | {"email": host.email.upper()}])
    appointment(outsider, 0, at(10), 1, people=[guest | {"email": "stale@example.org"}])
    appointment(host, 0, at(11), 1, hosts=[{"user_id": str(host.id)}], people=[guest])
    appointment(outsider, 1, at(9), 4)
    CalendarShare.objects.create(owner=outsider, viewer=host)

    host_filter = {"calendar_id": str(host.id)}
    hidden_before_share = cards.compute("table", GROUPED | {"filters": host_filter}, viewer.id)
    assert hidden_before_share["error"] is None
    assert hidden_before_share["groups"] == []
    share = CalendarShare.objects.create(owner=host, viewer=viewer)
    selected = GROUPED | {"filters": {"calendar_id__in": f"{host.id},{outsider.id}"}}
    result = cards.compute("table", selected, viewer.id)
    assert result["error"] is None
    assert [(row["key"], row["values"]) for row in result["groups"]] == [(str(host.id), ["2", "21"])]
    [row] = drill.list_items("table", selected, viewer.id, group={"key": str(host.id)})["results"]
    assert set(row) == {"id", "kind", "name", "booked_hours", "free_hours", "open_assignments"}
    assert str(row["id"]) == str(host.id)
    assert row["kind"] == "availability"
    assert row["open_assignments"] == 1
    assert "Private" not in str(row)
    assert b"Private" not in csv.render(result, "en")

    workload = selected | {"measures": [{"fn": "sum", "key": key} for key in ("free_hours", "open_assignments")]}
    assert cards.compute("table", workload, viewer.id)["total"]["values"] == ["21", "1"]
    take(visible_grant)
    assert cards.compute("table", workload, viewer.id)["total"]["values"] == ["21", "0"]
    share.delete()
    assert cards.compute("table", selected, viewer.id)["groups"] == []
    assert drill.list_items("table", selected, viewer.id)["results"] == []


def test_filters_stay_inside_one_hop_and_query_count_does_not_grow_per_calendar(workspace, make_user, work_week):
    viewer = make_user("viewer@example.org")
    shared = make_user("shared@example.org")
    CalendarShare.objects.create(owner=shared, viewer=viewer)
    with CaptureQueriesContext(connection) as few:
        baseline = cards.compute("table", GROUPED, viewer.id)
    assert baseline["error"] is None
    assert {row["key"] for row in baseline["groups"]} == {str(viewer.id), str(shared.id)}

    for number in range(8):
        owner = make_user(f"calendar-{number}@example.org")
        CalendarShare.objects.create(owner=owner, viewer=viewer)
        appointment(owner, 0, at(9), 1)
    with CaptureQueriesContext(connection) as many:
        result = cards.compute("table", GROUPED, viewer.id)
    assert result["error"] is None
    assert len(result["groups"]) == 10
    assert len(many) == len(few)
