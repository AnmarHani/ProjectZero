# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Response and resolution clocks. Each caller holds the parent request lock."""

from datetime import timedelta
from math import ceil

from django.utils import timezone

from projectzero.core.calendar import add_working_time, org_calendar, working_duration_between
from projectzero.core.calendar_models import Calendar
from projectzero.req import events
from projectzero.req.models import Status, Target

Standard = Status.Standard
Kind = Target.Kind
WAITING = Standard.WAITING_FOR_REQUESTER
MINUTE = timedelta(minutes=1)


def _calendar(calendar_id):
    calendar = (calendar_id and Calendar.objects.filter(pk=calendar_id).first()) or org_calendar()
    calendar.holiday_dates = {holiday.on_date for holiday in calendar.holidays.all()}
    return calendar


def _start(request):
    settings = request.type_version.definition.get("targets")
    if not settings:
        return
    calendar = _calendar(request.department.calendar_id)
    limits = settings.get(request.issue.priority, {})
    # Follow every configured kind from Open, even when only a later priority has a limit.
    for kind in {kind for by_kind in settings.values() for kind in by_kind}:
        clock = Target(
            request=request,
            kind=kind,
            minutes=limits.get(kind),
            calendar_id=calendar.pk,
            started_at=request.opened_at,
            running_since=request.opened_at,
        )
        _schedule(clock, calendar, request.opened_at)
        clock.save(force_insert=True)


def _schedule(clock, calendar, now):
    """Time in earlier stretches is already counted, even if priority has changed."""
    clock.due_at = clock.warn_at = clock.remaining_minutes = None
    if clock.minutes is None:
        return
    remaining = clock.minutes - clock.elapsed / MINUTE
    if clock.paused_at:
        clock.remaining_minutes = max(0, ceil(remaining))
        if remaining < 0 and not clock.breached_at:
            clock.breached_at = now
        return
    clock.due_at = clock.breached_at or add_working_time(clock.running_since, max(0, remaining), calendar)
    clock.warn_at = add_working_time(clock.running_since, max(0, remaining - clock.minutes / 5), calendar)
    if now > clock.due_at or remaining < 0:
        clock.breached_at = clock.due_at


def check(request, now):
    """Say once that a fifth of the time is left, and once that none is, whatever pauses there are."""
    for clock in Target.objects.of(request).filter(completed_at=None, breached_at=None):
        if clock.due_at and clock.due_at < now:
            clock.breached_at = clock.due_at
            events.emit("target_missed", request, kind=clock.kind)
        elif clock.warn_at and clock.warn_at <= now and not clock.warned_at:
            clock.warned_at = now
            events.emit("target_near", request, kind=clock.kind)
        else:
            continue
        clock.save()


def _stop(clock, calendar, now):
    if clock.running_since:
        clock.elapsed += working_duration_between(clock.running_since, now, calendar)
        clock.running_since = None
    if clock.due_at and now > clock.due_at:
        clock.breached_at = clock.due_at


def _complete(clock, calendar, now):
    _stop(clock, calendar, now)
    clock.completed_at = now
    clock.paused_at = clock.remaining_minutes = None
    if clock.minutes is not None:
        clock.met = clock.breached_at is None


def transition(request, before, after, first):
    if after == Standard.OPEN and first:
        return _start(request)
    if not request.opened_at or after == Standard.CLOSED:
        return
    if after == Standard.CANCELLED:
        Target.objects.of(request).filter(completed_at=None).delete()
        return
    if not {before, after} & {WAITING, Standard.RESOLVED}:
        return

    now = request.resolved_at or timezone.now()
    rows = Target.objects.of(request)
    if after == Standard.RESOLVED:
        rows = rows.filter(completed_at=None)
    else:
        # Neither waiting nor reopening restarts the response clock.
        rows = rows.filter(kind=Kind.RESOLUTION)
    calendar = None
    for clock in rows:
        calendar, was_missed = calendar or _calendar(clock.calendar_id), clock.breached_at
        if after == Standard.RESOLVED:
            _complete(clock, calendar, now)
        else:
            clock.completed_at = clock.met = None
            if after == WAITING:
                _stop(clock, calendar, now)
                clock.paused_at = now
            else:
                clock.paused_at = None
                clock.running_since = now
            _schedule(clock, calendar, now)
            if clock.breached_at and not was_missed:  # Before the regular check found out.
                events.emit("target_missed", request, kind=clock.kind)
        clock.save()


def replied(request, at):
    clock = Target.objects.of(request).filter(kind=Kind.RESPONSE, completed_at=None).first()
    if clock:
        _complete(clock, _calendar(clock.calendar_id), at)
        clock.save()


def priority_changed(request):
    settings = request.type_version.definition.get("targets") or {}
    limits = settings.get(request.issue.priority, {})
    now = timezone.now()
    calendar = None
    for clock in Target.objects.of(request).filter(completed_at=None):
        minutes = limits.get(clock.kind)
        if minutes != clock.minutes:
            clock.minutes = minutes
            clock.warned_at = clock.breached_at = None
            calendar = calendar or _calendar(clock.calendar_id)
            _schedule(clock, calendar, now)
            clock.save()
            if clock.breached_at:
                events.emit("target_missed", request, kind=clock.kind)
