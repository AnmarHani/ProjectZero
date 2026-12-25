# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from projectzero.items import meeting_upkeep


@shared_task
def tick():
    """Queue the upkeep of meetings. The job does the work, with its retries."""
    meeting_upkeep.queue()


@shared_task
def personal_calendly():
    """Pick up newly connected calendars and manual reads between periodic syncs."""
    from projectzero.items.calendly import personal

    personal.run_due()
