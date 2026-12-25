# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode

import pytest
from django.test import Client

from projectzero.items.meeting_models import CalendarShare, Meeting
from projectzero.req import queues
from projectzero.req.service import lifecycle
from projectzero.req.views import assigned_calendar
from projectzero.tests.desk import as_if, caller, desk, send  # noqa: F401
from projectzero.tests.give import give, take
from projectzero.tests.office import make_project
from plane.db.models import Issue, IssueAssignee

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]

START = datetime(2027, 3, 31, 21, tzinfo=UTC)  # April 1 in Riyadh
END = START + timedelta(days=1)
RANGE = {"start": START.isoformat(), "end": END.isoformat()}


def read(user, **params):
    response = caller(user)("GET", "meetings/assigned/?" + urlencode(RANGE | params))
    assert response.status_code == 200, response.content
    return response.json()


def test_active_assignment_uses_real_dates_or_opening_time_and_never_shares_requests(desk):  # noqa: F811
    reader = desk.omar
    reader.user_timezone = "Asia/Riyadh"
    reader.save(update_fields=["user_timezone"])
    assigned = send(desk.sara, desk.laptop, "Assigned")
    lifecycle.take(reader, assigned.pk)
    assigned = as_if(assigned, opened_at=START)
    as_if(send(desk.sara, desk.laptop, "Unassigned"), opened_at=START)
    CalendarShare.objects.create(owner=reader, viewer=desk.mona)
    assert read(desk.mona, shared=1)["requests"] == []
    assert read(desk.sara)["requests"] == []
    [row] = read(reader)["requests"]
    assert row["id"] == str(assigned.pk)
    assert row["number"] == queues.number(assigned.issue)
    assert row["title"] == "Assigned"
    assert row["target_date"] is None and row["start_date"] is None
    assert datetime.fromisoformat(row["opened_at"]) == START
    as_if(assigned, opened_at=END)
    assert not read(reader)["requests"]
    Issue.objects.filter(pk=assigned.pk).update(start_date=date(2027, 4, 1))
    [row] = read(reader)["requests"]
    assert row["start_date"] == "2027-04-01" and row["target_date"] is None
    Issue.objects.filter(pk=assigned.pk).update(target_date=date(2027, 4, 2))
    assert not read(reader)["requests"]
    Issue.objects.filter(pk=assigned.pk).update(target_date=date(2027, 4, 1))
    assert read(reader)["requests"][0]["target_date"] == "2027-04-01"
    lifecycle.release(reader, assigned.pk)
    assert read(reader)["requests"] == []


def test_only_live_meetings_reached_by_attendance_or_a_selected_direct_grant(workspace, make_user, monkeypatch):
    reader, host, other = (make_user(f"{name}@example.org") for name in ("reader", "host", "other"))
    guest = {"user_id": str(reader.id), "name": "Reader", "email": reader.email, "answers": [{"answer": "SECRET"}]}

    def appointment(owner, start=START, **extra):
        return Meeting.objects.create(
            owner=owner, is_personal=True, starts_at=start, ends_at=start + timedelta(hours=1), **extra
        )

    own = appointment(reader, START - timedelta(minutes=30))
    both = appointment(host, people=[guest, guest])
    shared = appointment(host, START + timedelta(hours=1))
    appointment(reader, START - timedelta(hours=1))
    appointment(reader, END)
    appointment(reader, cancelled_at=START)
    appointment(other, people=[guest | {"email": "old@example.org"}])
    CalendarShare.objects.create(owner=other, viewer=host)
    grant = CalendarShare.objects.create(owner=host, viewer=reader)
    mine = read(reader)
    assert [row["id"] for row in mine["meetings"]] == [str(own.id), str(both.id)]
    assert "SECRET" not in str(mine) and not mine["has_more"]
    assert mine["meetings"][1]["attending"] and not mine["meetings"][1]["shared_by"]
    monkeypatch.setattr(assigned_calendar, "PAGE_SIZE", 2)
    first = read(reader, shared=1)
    second = read(reader, shared=1, page=2)
    assert first["has_more"] and not second["has_more"]
    assert [r["id"] for r in first["meetings"] + second["meetings"]] == [str(own.id), str(both.id), str(shared.id)]
    grant.delete()
    assert read(reader, shared=1) == mine


def test_linked_appointment_is_not_an_assignment_and_losing_project_access_hides_the_link(workspace, make_user):
    reader = make_user("reader@example.org")
    project = make_project(workspace, "Private", "PVT")
    grant = give(reader, "editor", {"project": project.id})
    task = Issue.objects.create(project=project, name="Task")
    item = Issue.objects.create(project=project, name="Private item title")
    for record in (task, item):
        IssueAssignee.objects.create(issue=record, project=project, assignee=reader)
    meeting = Meeting.objects.create(issue=item, owner=reader, title="Briefing", starts_at=START, ends_at=END)
    client = Client()
    client.force_login(reader)
    for path in ("issues/", f"user-issues/{reader.id}/"):
        url = f"/api/workspaces/northwind/{path}"
        params = {"assignees": str(reader.id)}
        assert client.get(url, params).json()["total_count"] == 2
        [row] = client.get(url, params | {"exclude_meetings": 1}).json()["results"]
        assert row["id"] == str(task.id)
    [row] = read(reader)["meetings"]
    assert row["id"] == str(meeting.id) and row["item_key"] == f"PVT-{item.sequence_id}"
    take(grant)
    [row] = read(reader)["meetings"]
    assert row["item_key"] is None and row["title"] == "Briefing"
    give(reader, "reader", {"project": project.id})
    assert read(reader)["meetings"] == [row]
    Issue.objects.filter(pk=item.pk).update(state=project.states["cancelled"])
    assert not read(reader)["meetings"]


@pytest.mark.parametrize("bad", [{"shared": "any"}, {"page": 0}, {"start": "invalid"}, {"end": START.isoformat()}])
def test_bad_calendar_query_is_refused_in_the_readers_language(workspace, make_user, bad):
    reader = make_user("reader@example.org", language="ar")
    response = caller(reader)("GET", "meetings/assigned/?" + urlencode(RANGE | bad))
    assert response.status_code == 422
    assert "التقويم" in response.json()["message"]
