# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.proj.management.commands import pz_template_worker as worker
from projectzero.proj.tpl import runs, schedules

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("templates")]


def test_only_one_due_batch_runs_and_continuations_stay_local(monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(worker, "close_old_connections", lambda: None)
    sent, seen = [], []
    monkeypatch.setattr(jobs, "_send", sent.append)

    def execute(run_id, **options):
        seen.append(run_id)
        return len(seen) > 1

    monkeypatch.setattr(runs, "execute", execute)
    now = timezone.now()
    for kind in ("core.email", "templates.schedules", "auto.run", "templates.run.other"):
        Job.objects.create(kind=kind, run_at=now - timedelta(hours=1))
    Job.objects.create(kind=runs.JOB, run_at=now + timedelta(hours=1))
    run_id = str(uuid4())
    due = Job.objects.create(kind=runs.JOB, payload={"run_id": run_id}, dedupe_key=f"{runs.JOB}:{run_id}", private=True)
    with django_capture_on_commit_callbacks(execute=True):
        call_command("pz_template_worker", "--once")
    due.refresh_from_db()
    assert due.state == Job.State.DONE and seen == [run_id] and sent == []
    queued = Job.objects.get(kind=runs.JOB, dedupe_key=due.dedupe_key, state=Job.State.QUEUED)
    assert queued.private and queued.payload == due.payload
    call_command("pz_template_worker", "--once")
    call_command("pz_template_worker", "--once")
    assert seen == [run_id, run_id]
    assert Job.objects.filter(state=Job.State.QUEUED, attempts=0).count() == 5


def test_opt_in_ticks_only_recurring_work_locally(monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(worker, "close_old_connections", lambda: None)
    sent, seen = [], []
    monkeypatch.setattr(jobs, "_send", sent.append)
    monkeypatch.setattr(schedules, "tick", lambda: seen.append(True))
    Job.objects.create(kind="core.email")
    with django_capture_on_commit_callbacks(execute=True):
        call_command("pz_template_worker", "--once", "--schedules")
    assert seen == [True] and sent == []
    assert Job.objects.get(kind="core.email").attempts == 0
    assert Job.objects.get(kind=schedules.JOB).state == Job.State.DONE
