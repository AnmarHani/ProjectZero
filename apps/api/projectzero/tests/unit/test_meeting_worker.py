# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.core.job_models import Job
from projectzero.items import meeting_upkeep
from projectzero.items.management.commands.pz_meeting_worker import run_tick

pytestmark = [pytest.mark.unit, pytest.mark.django_db]


def test_read_now_does_not_process_any_other_queue(monkeypatch):
    now = timezone.now()
    seen = []
    monkeypatch.setattr(meeting_upkeep, "upkeep", lambda: seen.append("upkeep"))
    monkeypatch.setattr(meeting_upkeep.reading, "read", lambda: seen.append("read"))
    unrelated = Job.objects.create(kind="core.email", run_at=now - timedelta(hours=2), payload={})
    queued = Job.objects.create(kind=meeting_upkeep.KIND, run_at=now, payload={})
    run_tick(now)
    run_tick(now + timedelta(minutes=10))
    assert seen == ["upkeep", "read"]
    queued.refresh_from_db()
    unrelated.refresh_from_db()
    assert queued.state == Job.State.DONE
    assert unrelated.state == Job.State.QUEUED
    assert unrelated.attempts == 0
    Job.objects.filter(pk=queued.id).update(started_at=now - timedelta(minutes=16))
    run_tick(timezone.now())
    assert seen == ["upkeep", "read"] * 2


def test_does_not_interrupt_another_worker():
    now = timezone.now()
    Job.objects.create(kind=meeting_upkeep.KIND, state=Job.State.RUNNING, started_at=now)
    queued = Job.objects.create(kind=meeting_upkeep.KIND, run_at=now)
    run_tick(now)
    queued.refresh_from_db()
    assert queued.state == Job.State.QUEUED
