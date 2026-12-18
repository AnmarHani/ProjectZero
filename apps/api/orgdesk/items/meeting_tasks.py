# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from orgdesk.items import meeting_upkeep


@shared_task
def tick():
    """Queue the upkeep of meetings (TK-231). The job does the work, with its retries."""
    meeting_upkeep.queue()
