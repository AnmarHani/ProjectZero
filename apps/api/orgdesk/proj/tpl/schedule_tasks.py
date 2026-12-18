# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from orgdesk.proj.tpl import schedules


@shared_task
def tick():
    """Queue the job of recurring work (FR-24.59 to FR-24.64). The job does the work, with its retries."""
    schedules.queue()
