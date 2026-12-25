# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811

"""Date rules use the organization's calendar at dispatch and again before execution."""

from datetime import date, timedelta

import pytest
from django.utils import timezone
from freezegun import freeze_time

from projectzero.auto import dates, engine
from projectzero.auto.models import Rule, Run
from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import PROJECT_READ, PROJECT_AUTOMATION_MANAGE
from projectzero.items import item_values
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import roles
from projectzero.tests.give import give, take
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Issue, IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

DAY = date(2027, 2, 1)
# 00:10 on February 1st in Riyadh.
MIDNIGHT = "2027-01-31 21:10:00"


@pytest.fixture
def grant(office):
    OrgSettings.objects.update(timezone="Asia/Riyadh")
    return give(office.sara, [PROJECT_READ, PROJECT_AUTOMATION_MANAGE], {"project": office.web.id})


def make_rule(office, *, key="target_date", days=0, hour=0, state="on"):
    return Rule.objects.create(
        author=office.sara,
        project=office.web,
        name="Remind",
        state=state,
        trigger={"kind": "date_reached", "key": key, "days": days, "hour": hour},
        actions=[{"kind": "comment", "text": "Reminder"}],
    )


def make_item(office, *, state="unstarted", project=None, **data):
    place = project or office.web
    return Issue.objects.create(name="Item", project=place, state=place.states[state], **data)


def pending():
    return Job.objects.filter(kind=engine.KIND, state=Job.State.QUEUED)


@freeze_time(MIDNIGHT)
def test_local_and_global_schedulers_share_a_single_hourly_job(office, grant):
    assert dates.schedule() is None
    make_rule(office)
    first = dates.schedule()
    dates.tick()
    dates.schedule()
    assert Job.objects.filter(kind=dates.JOB).count() == 1
    assert jobs.run_job(first)
    dates.schedule()
    dates.tick()
    [next_job] = Job.objects.filter(kind=dates.JOB, state=Job.State.QUEUED)
    assert next_job.run_at == timezone.now() + timedelta(minutes=50)
    assert not pending().exists()


@freeze_time(MIDNIGHT)
def test_organization_day_and_offsets_only_enqueue_open_items_in_that_project_once(office, grant):
    before = make_rule(office, days=-2)
    after = make_rule(office, key="start_date", days=1)
    make_rule(office, days=-2, state="paused")
    make_rule(office, days=-2, state="off")
    make_rule(office, days=-2, hour=1)
    day = DAY + timedelta(days=2)
    due = make_item(office, target_date=day)
    started = make_item(office, start_date=DAY - timedelta(days=1))
    make_item(office, target_date=day, state="completed")
    make_item(office, target_date=day, state="cancelled")
    make_item(office, target_date=day, is_draft=True)
    make_item(office, target_date=day, archived_at=DAY)
    make_item(office, target_date=day, project=office.finance)
    make_item(office, target_date=day - timedelta(days=1))
    make_item(office)
    dates.sweep({})
    dates.sweep({})
    queued = list(pending())
    assert {(row.rule_id, row.payload["issue"]) for row in queued} == {
        (before.id, str(due.id)),
        (after.id, str(started.id)),
    }
    assert len(queued) == 2
    for job in queued:
        assert jobs.run_job(job.id)
        engine.run(job.payload)
    dates.sweep({})
    assert not pending().exists()
    assert set(Run.objects.values_list("occasion", "outcome")) == {
        ("date:target_date:2027-02-01", "done"),
        ("date:start_date:2027-02-01", "done"),
    }
    assert IssueComment.objects.filter(issue__in=[due, started]).count() == 2


def test_missed_hours_are_caught_up_only_on_the_same_day(office, grant):
    make_rule(office, hour=9)
    row = make_item(office, target_date=DAY)
    with freeze_time("2027-02-01 05:59:00"):
        dates.sweep({})
        assert not pending().exists()
    with freeze_time("2027-02-01 17:00:00"):
        dates.sweep({})
        [job] = pending()
        assert job.payload["issue"] == str(row.id)
    with freeze_time("2027-02-02 17:00:00"):
        assert jobs.run_job(job.id)
        dates.sweep({})
        assert not pending().exists()
        assert Run.objects.get().outcome == "skipped"
        assert not IssueComment.objects.filter(issue=row).exists()


@freeze_time(MIDNIGHT)
def test_changed_date_and_closed_item_are_rechecked_before_work(office, grant):
    make_rule(office)
    delayed = make_item(office, target_date=DAY)
    closed = make_item(office, target_date=DAY)
    dates.sweep({})
    Issue.objects.filter(id=delayed.id).update(target_date=DAY + timedelta(days=1))
    Issue.objects.filter(id=closed.id).update(state=office.web.states["cancelled"])
    for job in list(pending()):
        assert jobs.run_job(job.id)
    assert Run.objects.filter(outcome="skipped").count() == 2
    assert not IssueComment.objects.filter(issue__in=[delayed, closed]).exists()


@freeze_time(MIDNIGHT)
def test_private_field_never_signals_that_a_date_matched(office, grant):
    field = Field.objects.create(project=office.web, scope_type="project", type="date", name_en="Private review")
    row = make_item(office)
    item_values.write(office.sara, row.id, {str(field.id): DAY.isoformat()})
    rule = make_rule(office, key=f"customproperty_{field.id}")
    restriction = FieldRole.objects.create(field=field, role=roles.builtin("manager"), can_view=True)
    dates.sweep({})
    assert not pending().exists() and not Run.objects.exists()
    restriction.delete()
    dates.sweep({})
    [job] = pending()
    assert dates.still_due(rule, row.id, job.payload["event"])
    FieldRole.objects.create(field=field, role=roles.builtin("manager"), can_view=True)
    assert not dates.still_due(rule, row.id, job.payload["event"])
    assert jobs.run_job(job.id)
    assert not IssueComment.objects.filter(issue=row).exists()


@freeze_time(MIDNIGHT)
def test_owner_losing_the_manage_grant_cannot_schedule(office, grant):
    make_rule(office)
    make_item(office, target_date=DAY)
    take(grant)
    dates.sweep({})
    assert not pending().exists() and not Run.objects.exists()
