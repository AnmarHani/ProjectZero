# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Flows that start by the clock of the organization. What was missed while the server was off runs once."""

from calendar import monthrange
from datetime import UTC, datetime, time, timedelta

from celery import shared_task
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from projectzero.auto.flow import check, flows, run, steps, triggers
from projectzero.auto.flow.steps import Field
from projectzero.auto.flow_models import Timer
from projectzero.auto.registry import Bad
from projectzero.core import calendar, zones
from projectzero.core.models import OrgSettings

SCHEDULE = "schedule"
# What `step` counts, and between which numbers.
STEPS = {"minutes": (5, 1440), "hour": (1, 24), "day": (1, 30), "week": (1, 12), "month": (1, 12)}
USUAL = {"every": "week", "step": 1, "time": "09:00", "weekdays": [0], "day": 1, "workdays_only": False}


@check.of_type("repeat")
def _repeat(value, field, at):
    """`weekdays` has Monday as 0. A `day` that a month does not have is its last one."""
    if not isinstance(value, dict):
        raise Bad("bad_value")
    found = {key: value.get(key, usual) for key, usual in USUAL.items()}
    if not isinstance(found["every"], str) or found["every"] not in STEPS:
        raise Bad("bad_value", "every")
    least, most = STEPS[found["every"]]
    if type(found["step"]) is not int or not least <= found["step"] <= most:
        raise Bad("out_of_range", "step")
    if type(found["day"]) is not int or not 1 <= found["day"] <= 31:
        raise Bad("out_of_range", "day")
    if not isinstance(found["time"], str) or not check.TIME.fullmatch(found["time"]):
        raise Bad("bad_time", "time")
    days = found["weekdays"]
    if not isinstance(days, list) or not all(type(day) is int and 0 <= day <= 6 for day in days):
        raise Bad("bad_value", "weekdays")
    if found["every"] == "week" and not days:
        raise Bad("required", "weekdays")
    if not isinstance(found["workdays_only"], bool):
        raise Bad("bad_value", "workdays_only")
    return found


def next_after(repeat, now):
    """The first moment after `now`, or None when no day ever fits."""
    zone, week = zones.organization(), calendar.working_week()
    first = now.astimezone(zone).date()
    for offset in range(5 * 366):
        day = first + timedelta(days=offset)
        if not _fits(repeat, day, week):
            continue
        for when in _times(repeat, day, zone):
            if when > now:
                return when
    return None


def _fits(repeat, day, week):
    every, step = repeat["every"], repeat["step"]
    if every == "month":
        # A day that is not worked gives way to the next one that is, which can be in the next month.
        return any(_moved(repeat, target, week) == day for target in _targets(repeat, day))
    if repeat["workdays_only"] and not week.is_working_day(day):
        return False
    if every == "day":
        return day.toordinal() % step == 0
    if every == "week":
        begins = day - timedelta(days=(day.weekday() - week.week_starts) % 7)
        return day.weekday() in repeat["weekdays"] and begins.toordinal() // 7 % step == 0
    return True


def _targets(repeat, day):
    for month in (day.replace(day=1), day.replace(day=1) - timedelta(days=1)):
        if (month.year * 12 + month.month) % repeat["step"] == 0:
            yield month.replace(day=min(repeat["day"], monthrange(month.year, month.month)[1]))


def _moved(repeat, day, week):
    for _ in range(31):
        if not repeat["workdays_only"] or week.is_working_day(day):
            return day
        day += timedelta(days=1)
    return None


def _times(repeat, day, zone):
    """In UTC, because a day with a change of the clock has 23 or 25 hours."""
    if repeat["every"] not in ("minutes", "hour"):
        yield datetime.combine(day, time.fromisoformat(repeat["time"]), zone).astimezone(UTC)
        return
    when = datetime.combine(day, time(), zone).astimezone(UTC)
    end = datetime.combine(day + timedelta(days=1), time(), zone).astimezone(UTC)
    gap = timedelta(minutes=repeat["step"] * (60 if repeat["every"] == "hour" else 1))
    while when < end:
        yield when
        when += gap


def _never(place, user_id, params):
    if next_after(_repeat(params["repeat"], None, None), timezone.now()) is None:
        raise Bad("never_starts", "repeat")


def _now(ctx, event):
    return {"now": event.get("at") or timezone.now().astimezone(zones.organization()).isoformat()}


steps.register_trigger(
    SCHEDULE,
    icon="alarm-clock",
    fields=(Field("repeat", "repeat", required=True, default=USUAL),),
    load=_now,
    check=_never,
    sample={"now": "2030-01-06T09:00:00+00:00"},
)


def _wanted(rule):
    if rule.state != "on" or not rule.live:
        return {}
    return {id: _repeat(params["repeat"], None, None) for id, params in triggers.nodes(rule, SCHEDULE)}


@flows.on_live
def keep(rule):
    """One timer for each schedule of what is live, from now on."""
    now, wanted = timezone.now(), _wanted(rule)
    rule.timers.exclude(node__in=wanted).delete()
    for node, repeat in wanted.items():
        _set_timer(rule, node, next_after(repeat, now))


def _set_timer(rule, node, next_at):
    """No timer while no day fits. New working days can bring it back."""
    if next_at:
        Timer.objects.update_or_create(rule=rule, node=node, defaults={"next_at": next_at})
    else:
        rule.timers.filter(node=node).delete()


@receiver(post_save, sender=OrgSettings, dispatch_uid="pz_auto_timers")
def _clock_changed(sender, created, **kwargs):
    """The time zone or the working days may be others now. What is due already still runs."""
    if created:
        return
    now = timezone.now()
    for rule in triggers.live(SCHEDULE):
        due = set(rule.timers.filter(next_at__lte=now).values_list("node", flat=True))
        for node, repeat in _wanted(rule).items():
            if node not in due:
                _set_timer(rule, node, next_after(repeat, now))


@shared_task
def tick():
    """Once a minute: begin what is due. However long it was missed, it runs once."""
    while _one():
        pass


@transaction.atomic
def _one():
    now = timezone.now()
    due = Timer.objects.select_for_update(of=("self",), skip_locked=True).filter(next_at__lte=now)
    timer = due.select_related("rule__live", "rule__author").order_by("next_at").first()
    if not timer:
        return False
    # Failures and a person who left turn a flow off without asking its timers.
    repeat = _wanted(timer.rule).get(timer.node)
    following = repeat and next_after(repeat, now)
    if not following:
        timer.delete()
        return True
    about = {"event": {"at": now.astimezone(zones.organization()).isoformat()}}
    occasion = f"time:{timer.node}:{timer.next_at.isoformat()}"
    run.begin(timer.rule.live, timer.node, source=SCHEDULE, author=timer.rule.author, occasion=occasion, **about)
    timer.next_at = following
    timer.save(update_fields=["next_at", "updated_at"])
    return True
