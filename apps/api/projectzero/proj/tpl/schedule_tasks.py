# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from projectzero.proj.tpl import schedules


@shared_task
def tick():
    """Queue the job of recurring work. The job does the work, with its retries."""
    schedules.queue()
