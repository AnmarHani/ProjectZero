# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task
from celery.signals import task_failure

from projectzero.core import jobs
from projectzero.core.job_models import TaskFailure


@shared_task
def run_due_jobs():
    jobs.run_due()


@shared_task
def run_one_job(job_id):
    jobs.run_job(job_id)


@shared_task
def clean_jobs():
    jobs.clean()


@task_failure.connect
def record_task_failure(sender=None, task_id=None, exception=None, args=None, kwargs=None, **_):
    """List Plane's failed tasks for the admins. Our own work is in the job table, with its result."""
    if not sender.name.startswith("projectzero."):
        TaskFailure.objects.create(
            task_name=sender.name, task_id=task_id or "", error=jobs.describe(exception, args, kwargs)
        )
