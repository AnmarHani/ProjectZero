# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Finish template batches on a local preview with the regular workers stopped."""

import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from projectzero.core import jobs
from projectzero.proj.tpl import runs, schedules as recurring

POLL_SECONDS = 3
TICK_SECONDS = 15 * 60


class Command(BaseCommand):
    help = "Run queued template batches without starting the general workers."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Process one due template job and exit.")

        parser.add_argument("--schedules", action="store_true", help="Also process repeating work every 15 minutes.")

    def handle(self, *, once, schedules, **options):
        kinds = (runs.JOB, recurring.JOB) if schedules else (runs.JOB,)
        next_tick = 0
        while True:
            close_old_connections()
            if schedules and time.monotonic() >= next_tick:
                recurring.queue(dispatch=False)
                next_tick = time.monotonic() + TICK_SECONDS
            count = jobs.run_local_batch(kinds, 1)
            if once:
                return
            if not count:
                time.sleep(POLL_SECONDS)
