# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from projectzero.proj import budget_notices, time_entries


@shared_task
def tick():
    """Queue the stop of timers left running for 12 hours, and a look at the budgets. The jobs do the work, with their
    retries."""
    time_entries.queue()
    budget_notices.queue()
