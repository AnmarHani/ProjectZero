# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.items import changes, definitions, formulas
from projectzero.items.field_models import Value
from projectzero.items.management.commands import pz_formula_worker as worker
from projectzero.tests.desk import both
from projectzero.tests.give import give
from projectzero.tests.office import make_project
from plane.db.models import Issue

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("formulas")]


def test_saved_formula_and_builtin_changes_refresh_existing_item(
    workspace, make_user, monkeypatch, django_capture_on_commit_callbacks
):
    project = make_project(workspace, "Website", "WEB")
    manager = make_user("manager@formula.example.com")
    give(manager, "manager", {"project": project.id})
    item = Issue.objects.create(
        project=project,
        workspace=workspace,
        name="Launch",
        state=project.states["unstarted"],
        start_date=date(2027, 1, 3),
        target_date=date(2027, 1, 5),
    )
    worker.run_tick(automations=True)
    field = definitions.create(
        manager, {"project": str(project.id)}, {"type": "formula", "name": both("Span"), "config": {"source": "1"}}
    )
    results = Value.objects.filter(issue=item, field=field)
    assert not results.exists()
    worker.run_tick(automations=True)
    assert results.get().value_number == 1

    definitions.update(manager, field, {"config": {"source": "DAYS({Due date}, {Start date})"}})
    # Force a continuation even with one item. The local worker must pick it up without a Celery message.
    monkeypatch.setattr(formulas, "BATCH", 1)
    sent = []
    monkeypatch.setattr(jobs, "_send", sent.append)
    with django_capture_on_commit_callbacks(execute=True):
        worker.run_tick(automations=True)
    assert sent == []
    assert Job.objects.filter(kind="items.formula_changed", payload__after=str(item.id), state=Job.State.DONE).exists()
    assert results.get().value_number == 2

    Issue.objects.filter(id=item.id).update(target_date=date(2027, 1, 10))
    worker.run_tick(automations=True)
    assert results.get().value_number == 7
    with django_capture_on_commit_callbacks(execute=True):
        normal = jobs.enqueue("items.recalculate", {"issue_ids": []})
    assert sent == [normal]


def test_once_bounds_the_batch_and_skips_unrelated_and_future_jobs(monkeypatch):
    now = timezone.now()
    for kind in ("core.email", "core.email.resend", "items.purge_field", "items.formula_changed.other"):
        Job.objects.create(kind=kind, run_at=now - timedelta(hours=1))
    Job.objects.create(kind="items.formulas_today", run_at=now + timedelta(days=1))
    due = Job.objects.create(kind="items.formulas_today", run_at=now)
    recalc = Job.objects.create(kind="items.recalculate", payload={"issue_ids": []})
    monkeypatch.setattr(worker, "BATCH_SIZE", 1)
    # pytest holds this connection open for rollback.
    monkeypatch.setattr(worker, "close_old_connections", lambda: None)
    call_command("pz_formula_worker", "--once")
    due.refresh_from_db()
    assert due.state == Job.State.DONE
    recalc.refresh_from_db()
    assert recalc.state == Job.State.QUEUED
    assert worker.run_tick() == 1
    assert worker.run_tick() == 0
    untouched = Job.objects.exclude(id__in=[due.id, recalc.id])
    assert untouched.filter(state=Job.State.QUEUED, attempts=0).count() == 5


@pytest.mark.parametrize("include_formula", [True, False])
def test_shared_change_feed_waits_for_general_worker(include_formula):
    pending = Job.objects.create(kind=changes.KIND, payload={"issue": str(uuid4())})
    recalc = Job.objects.create(kind="items.recalculate", payload={"issue_ids": []})
    seen = []
    if not include_formula:
        changes.stop_listening(formulas.after_item_change)
    changes.listen(seen.append)
    try:
        worker.run_tick()
    finally:
        changes.stop_listening(seen.append)
        changes.listen(formulas.after_item_change)
    pending.refresh_from_db()
    recalc.refresh_from_db()
    assert seen == []
    assert (pending.state, pending.attempts) == (Job.State.QUEUED, 0)
    assert recalc.state == Job.State.DONE


def test_failed_and_interrupted_jobs_retry_only_for_formulas():
    now = timezone.now()
    old = now - jobs.STUCK_AFTER - timedelta(minutes=1)
    mail = Job.objects.create(kind="core.email", state=Job.State.RUNNING, started_at=old)
    active = Job.objects.create(kind="items.recalculate", state=Job.State.RUNNING, started_at=now)
    stuck = Job.objects.create(kind="items.recalculate", state=Job.State.RUNNING, started_at=old)
    broken = Job.objects.create(kind="items.formula_changed", payload={})
    worker.run_tick()
    for job in (stuck, broken):
        job.refresh_from_db()
        assert (job.state, job.attempts) == (Job.State.QUEUED, 1)
        assert job.run_at >= now + jobs.RETRY_AFTER[0]
    for job in (mail, active):
        job.refresh_from_db()
        assert (job.state, job.attempts) == (Job.State.RUNNING, 0)
