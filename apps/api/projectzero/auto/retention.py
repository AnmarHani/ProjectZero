# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta

from celery import shared_task
from django.db.models import Q, TextField
from django.db.models.functions import Cast
from django.utils import timezone

from projectzero.auto.flow_models import FlowRun, Step, Version
from projectzero.auto.models import Run
from projectzero.core import jobs

JOB = "auto.prune_runs"
KEEP = timedelta(days=90)


def _old():
    """What was started so long ago. A flow waits no longer than a month, so none of its runs is still open."""
    before = timezone.now() - KEEP
    drafts = Version.objects.filter(number=None, created_at__lt=before).exclude(
        id__in=FlowRun.objects.filter(started_at__gte=before).values("version")
    )
    return Run.objects.filter(started_at__lt=before), FlowRun.objects.filter(started_at__lt=before), drafts


def schedule_local():
    if any(rows.exists() for rows in _old()):
        jobs.enqueue(JOB, {}, dedupe_key=JOB, dispatch=False)


@shared_task
def tick():
    jobs.enqueue(JOB, {}, dedupe_key=JOB)


@jobs.handler(JOB)
def prune_runs(payload):
    for rows in _old():
        rows.delete()


def forget(item_id):
    """The runs that are about this item or have read it, because they keep its title, its answers and what they wrote
    about it. An item that is deleted for good goes from them too, and one that still waits has lost its subject."""
    names_it = Q(kept__contains=str(item_id))
    steps = Step.objects.annotate(kept=Cast("output", TextField())).filter(names_it)
    runs = FlowRun.objects.annotate(kept=Cast("input", TextField()))
    runs.filter(names_it | Q(issue_id=item_id) | Q(pk__in=steps.values("run"))).delete()
