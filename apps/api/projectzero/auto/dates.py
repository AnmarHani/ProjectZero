# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Hourly date rules, including any missed hours of the current organization day."""

from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from celery import shared_task
from django.db.models import Exists
from django.utils import timezone

from projectzero.auto import events, kinds, registry
from projectzero.auto.models import Rule, Run
from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import DEPT_SETTINGS_MANAGE, PROJECT_AUTOMATION_MANAGE, PROJECT_READ
from projectzero.items import status_sets, values
from projectzero.org import access

JOB = "auto.dates"
BATCH = 500


def local_now():
    return timezone.localtime(timezone.now(), ZoneInfo(OrgSettings.get().timezone))


def _rules():
    return Rule.objects.filter(state="on", author__is_active=True, trigger__kind="date_reached")


def _queue(hour, *, dispatch):
    key = f"{JOB}:{hour.isoformat()}"
    # The queue's unique constraint handles simultaneous pollers. A completed job still counts for this hour.
    if Job.objects.filter(kind=JOB, dedupe_key=key).exists():
        return None
    return jobs.enqueue(JOB, {}, dedupe_key=key, run_at=hour, dispatch=dispatch)


def schedule(*, local=True):
    from projectzero.auto.flow import triggers

    if _rules().exists() or triggers.wait_for_dates():
        return _queue(local_now().replace(minute=0, second=0, microsecond=0), dispatch=not local)
    return None


@shared_task
def tick():
    schedule(local=False)


def _due(rule, now):
    trigger = rule.trigger
    if rule.state != "on" or not rule.author.is_active or trigger.get("kind") != "date_reached":
        return None
    required = {DEPT_SETTINGS_MANAGE} if rule.department_id else {PROJECT_READ, PROJECT_AUTOMATION_MANAGE}
    if not required <= access.permissions(rule.author_id, rule.place):
        return None
    # A hidden date must not even result in a job revealing that something is due.
    try:
        registry.get_trigger("date_reached", rule.place).check(trigger, rule.place, rule.author_id)
    except registry.Bad:
        return None
    if trigger["hour"] > now.hour:
        return None
    day = now.date() - timedelta(days=trigger["days"])
    if rule.department_id:
        rows = registry.requests.open_rows(rule, rule.author_id)
    else:
        rows = (
            events.project_items()
            .filter(project_id=rule.project_id, completed_at=None)
            .exclude(state__group__in=status_sets.FINISHED)
        )
    key = trigger["key"]
    if key in kinds.DATES:
        return rows.filter(**{("issue__" if rule.department_id else "") + key: day})
    dates = values.for_outer(key.removeprefix(kinds.PREFIX)).filter(value_date=day)
    return rows.filter(Exists(dates))


def still_due(rule, issue_id, event):
    """Recheck the date and visibility at execution. A queued reminder may have become stale."""
    now = local_now()
    if event.get("date") != now.date().isoformat() or event.get("key") != rule.trigger.get("key"):
        return False
    rows = _due(rule, now)
    return rows is not None and rows.filter(pk=issue_id).exists()


@jobs.handler(JOB)
def sweep(payload):
    from projectzero.auto.engine import enqueue
    from projectzero.auto.flow import triggers

    now = local_now()
    today = now.date().isoformat()
    active = _rules().select_related("author").order_by("id")
    if not active.exists() and not triggers.wait_for_dates():
        return
    next_hour = (now.astimezone(UTC) + timedelta(hours=1)).astimezone(now.tzinfo)
    _queue(next_hour.replace(minute=0, second=0, microsecond=0), dispatch=False)
    for rule in active.iterator(chunk_size=BATCH):
        rows = _due(rule, now)
        if rows is None:
            continue
        key = rule.trigger["key"]
        event = {"kind": "date_reached", "key": key, "date": today}
        occasion = f"date:{key}:{today}"
        # Skip previous hours' claims cheaply. The worker's unique claim is authoritative across concurrent sweeps.
        claimed = Run.objects.filter(rule=rule, occasion=occasion).values("issue_id")
        ids = rows.exclude(pk__in=claimed).order_by("pk").values_list("pk", flat=True)
        for issue_id in ids.iterator(chunk_size=BATCH):
            enqueue(rule, issue_id, occasion=occasion, event=event)
    triggers.sweep_dates(now)
