# SPDX-License-Identifier: AGPL-3.0-only

"""Once a day: what came yesterday, for the owners of the forms, and files that nobody sent."""

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from projectzero.core import jobs
from projectzero.forms import files, notices
from projectzero.forms.form_models import Answer, AnswerFile
from projectzero.items.exports import org_zone

JOB = "forms.upkeep"
AT = 8


@shared_task
def tick():
    """The job does not depend on any answer, so its time tells nothing about one."""
    if timezone.now().astimezone(org_zone()).hour == AT:
        jobs.enqueue(JOB, {}, dedupe_key=JOB)


@jobs.handler(JOB)
def _run(payload):
    now = timezone.now()
    today = now.astimezone(org_zone()).date()
    # `summary.let_go` says why they wait.
    Answer.objects.filter(held=True, day__lt=today).update(held=False)
    notices.daily(today - timedelta(days=1))
    files.forget(AnswerFile.objects.filter(answer=None, created_at__lt=now - timedelta(days=1)))
