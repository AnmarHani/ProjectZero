# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from orgdesk.proj import time_entries


@shared_task
def tick():
    """Queue the stop of timers left running for 12 hours (FR-25). The job does the work, with its retries."""
    time_entries.queue()
