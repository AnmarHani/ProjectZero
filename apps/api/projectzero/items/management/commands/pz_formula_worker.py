# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Refresh calculated fields and optionally run project rules on a local installation."""

import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from projectzero.core import jobs
from projectzero.items import changes, formulas

FORMULA_KINDS = ("items.formula_changed", "items.recalculate", "items.formulas_today")
AUTOMATION_KINDS = ("auto.run", "auto.flow", "auto.dates", "auto.prune_runs")
BATCH_SIZE = 25
POLL_SECONDS = 3


def run_tick(*, automations=False):
    kinds = FORMULA_KINDS
    if automations:
        from projectzero.auto import events

        kinds += AUTOMATION_KINDS
        if changes.only_listener(formulas.after_item_change, events.after_item_change):
            kinds += (changes.KIND,)
    elif changes.only_listener(formulas.after_item_change):
        kinds += (changes.KIND,)
    return jobs.run_local_batch(kinds, BATCH_SIZE)


class Command(BaseCommand):
    help = "Refresh local formula fields and optionally run project rules while the general workers are stopped."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Process one batch of due jobs and exit.")
        parser.add_argument("--automations", action="store_true", help="Also process project automation rules.")

    def handle(self, *, once, automations, **kwargs):
        next_schedule = 0
        next_prune = 0
        while True:
            close_old_connections()
            if automations and time.monotonic() >= next_schedule:
                from projectzero.auto import dates, health, retention
                from projectzero.auto.flow import run, schedule

                health.check_inactive_owners()
                dates.schedule()
                schedule.tick()
                run.sweep()
                if time.monotonic() >= next_prune:
                    retention.schedule_local()
                    next_prune = time.monotonic() + 86400
                next_schedule = time.monotonic() + 60
            count = run_tick(automations=automations)
            if once:
                return
            if count < BATCH_SIZE:
                time.sleep(POLL_SECONDS)
