# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import UTC, datetime, timedelta

import pytest

from projectzero.items import calendar
from projectzero.items.meeting_models import CalendarShare, Meeting
from projectzero.org.access import scoped
from projectzero.tests.give import give, take
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]


def test_workload_requires_both_calendar_sharing_and_project_visibility(workspace, make_user):
    manager = make_user("manager@example.org")
    member = make_user("member@example.org")
    project = Project.objects.create(name="Team", identifier="TASKS", workspace=workspace, network=0)
    give(member, "editor", {"project": project.id})
    grant = give(manager, "editor", {"project": project.id})
    start = datetime(2027, 1, 10, 9, tzinfo=UTC)
    end = start + timedelta(hours=1)
    for name, group in [("Open", "started"), ("Done", "completed"), ("Meeting", "started")]:
        state = State.objects.create(name=name, project=project, group=group, color="#60646C")
        item = Issue.objects.create(name=name, project=project, state=state)
        IssueAssignee.objects.create(assignee=member, issue=item, project=project)
        if name == "Meeting":
            Meeting.objects.create(issue=item, owner=member, starts_at=start, ends_at=end)
    assert scoped.work_items(manager.id).queryset.count() == 3
    assert str(member.id) not in calendar.directory(manager, start, end)["open_tasks"]
    share = CalendarShare.objects.create(owner=member, viewer=manager)
    assert calendar.directory(manager, start, end)["open_tasks"][str(member.id)] == 1
    take(grant)
    assert calendar.directory(manager, start, end)["open_tasks"][str(member.id)] == 0
    share.delete()
    assert str(member.id) not in calendar.directory(manager, start, end)["open_tasks"]
