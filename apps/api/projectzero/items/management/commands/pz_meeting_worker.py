# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Run only meetings on a local installation where the general Celery workers are stopped."""

import time
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.items import meeting_upkeep
from projectzero.items.calendly.connection import INTERVAL_MINUTES

POLL_SECONDS = 10


def run_tick(now):
    """Respect a concurrent worker, then prefer an explicit Read now over periodic maintenance."""
    queue = Job.objects.filter(kind=meeting_upkeep.KIND)
    if queue.filter(state=Job.State.RUNNING, started_at__gt=now - jobs.STUCK_AFTER).exists():
        return
    pending = queue.filter(state=Job.State.QUEUED, run_at__lte=now).order_by("run_at").first()
    if pending:
        jobs.run_job(pending.id)
        return
    # Retain the last tick across container restarts. A private worker has no need to publish to RabbitMQ.
    if queue.filter(started_at__gt=now - timedelta(minutes=INTERVAL_MINUTES)).exists():
        return
    job, _ = queue.get_or_create(
        kind=meeting_upkeep.KIND,
        state=Job.State.QUEUED,
        dedupe_key=meeting_upkeep.KIND,
        defaults={"payload": {}, "run_at": now},
    )
    jobs.run_job(job.id)


class Command(BaseCommand):
    help = "Process only meeting jobs and personal Calendly reads."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *, once, **kwargs):
        from projectzero.items.calendly import personal

        while True:
            close_old_connections()
            run_tick(timezone.now())
            personal.run_due()
            if once:
                return
            time.sleep(POLL_SECONDS)
