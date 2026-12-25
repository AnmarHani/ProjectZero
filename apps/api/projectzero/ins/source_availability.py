# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Meeting-free working time and current assignments for explicitly accessible calendars."""

from collections import defaultdict
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from django.contrib.postgres.fields import ArrayField
from django.db.models import Case, DecimalField, F, IntegerField, JSONField, Q, UUIDField, Value, When
from django.db.models.expressions import RawSQL
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from projectzero.core import calendar as work_calendar
from projectzero.core.errors import Invalid
from projectzero.core.models import OrgSettings
from projectzero.ins import sources
from projectzero.ins.source_filters import uuid_condition
from projectzero.ins.sources import GroupDef, MeasureDef
from projectzero.items import calendar
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org import people
from projectzero.org.access import scoped
from plane.utils.filters import IssueFilterSet

_HOUR_FIELD = DecimalField(max_digits=12, decimal_places=6)


def _week_bounds(settings, now):
    today = now.astimezone(ZoneInfo(settings.timezone or "UTC")).date()
    first = today - timedelta(days=(today.weekday() - settings.week_starts) % 7)
    return first, first + timedelta(days=6)


def period(now=None):
    """Inclusive dates of the current organization week."""
    return _week_bounds(OrgSettings.get(), now or timezone.now())


def _allowed(viewer_id):
    return people.active().filter(Q(pk=viewer_id) | Q(pk__in=calendar.shared_by(viewer_id).values("pk")))


def _merged(intervals):
    result = []
    for start, end in sorted(intervals):
        if result and start <= result[-1][1]:
            left, right = result[-1]
            result[-1] = left, max(right, end)
        else:
            result.append((start, end))
    return result


def _hours(elapsed):
    seconds = Decimal(elapsed.days * 86400 + elapsed.seconds) + Decimal(elapsed.microseconds).scaleb(-6)
    return (seconds / 3600).quantize(Decimal("0.000001"))


def _work_intervals(settings, start, end):
    configured = settings.default_calendar
    week = configured.week if configured else work_calendar._week(work_calendar.SUNDAY_TO_THURSDAY)
    if not any(week):
        return []
    holidays = set(configured.holidays.values_list("on_date", flat=True)) if configured else set()
    schedule = SimpleNamespace(week=week, timezone=settings.timezone or "UTC", holiday_dates=holidays)
    return _merged(work_calendar._intervals(start, schedule, end))


# Just the eligible IDs for each appointment, using the same email check as calendar.on_calendars.
# Project titles, meeting descriptions, invitee email addresses and answers stay in the database.
_ATTENDEES = """
    ARRAY(
        SELECT member.id
        FROM jsonb_array_elements(pz_items_meeting.people) AS guest
        JOIN users AS member ON member.id::text = guest ->> 'user_id'
        WHERE member.id = ANY(%s::uuid[]) AND member.is_active AND NOT member.is_bot
          AND (COALESCE(guest ->> 'email', '') = '' OR LOWER(guest ->> 'email') = LOWER(member.email))
    )
"""


def _bookings(ids, start, end):
    busy = defaultdict(list)
    owner = Case(When(owner=None, source_event=None, then=F("issue__created_by_id")), default=F("owner_id"))
    hosts = RawSQL("jsonb_path_query_array(pz_items_meeting.hosts, '$[*].user_id')", (), output_field=JSONField())
    attendees = RawSQL(_ATTENDEES, [sorted(ids)], output_field=ArrayField(UUIDField()))
    rows = (
        calendar.on_calendars(ids)
        .filter(starts_at__lt=end, ends_at__gt=start, cancelled_at=None)
        .exclude(issue__state__group="cancelled")
        .annotate(_owner=owner, _hosts=hosts, _attendees=attendees)
        .order_by()
        .values_list("starts_at", "ends_at", "_owner", "_hosts", "_attendees")
    )
    for begins, ends, host, cohosts, guests in rows:
        included = ids.intersection({str(host), *map(str, cohosts), *map(str, guests)})
        for person in included:
            busy[person].append((begins, ends))
    return busy


def _overlap(bookings, work):
    return sum(
        (
            max(timedelta(), min(end, stop) - max(start, begin))
            for start, end in _merged(bookings)
            for begin, stop in work
        ),
        timedelta(),
    )


def visible_availability(viewer_id):
    allowed = _allowed(viewer_id)
    ids = {str(pk) for pk in allowed.values_list("id", flat=True)}
    if not ids:
        return allowed.none().annotate(
            booked_hours=Value(Decimal(0), output_field=_HOUR_FIELD),
            free_hours=Value(Decimal(0), output_field=_HOUR_FIELD),
            open_assignments=Value(0),
        )

    settings = OrgSettings.get()
    first, last = _week_bounds(settings, timezone.now())
    zone = ZoneInfo(settings.timezone or "UTC")
    start = datetime.combine(first, time.min, zone).astimezone(UTC)
    end = datetime.combine(last + timedelta(days=1), time.min, zone).astimezone(UTC)
    work = _work_intervals(settings, start, end)
    working = sum((right - left for left, right in work), timedelta())
    busy = _bookings(ids, start, end) if work else {}
    open_tasks = calendar.open_tasks(viewer_id, ids)

    totals = {"booked_hours": {}, "free_hours": {}, "open_assignments": {}}
    for person in sorted(ids):
        booked = _overlap(busy.get(person, ()), work)
        totals["booked_hours"][person] = _hours(booked)
        totals["free_hours"][person] = _hours(working - booked)
        totals["open_assignments"][person] = open_tasks[person]

    annotations = {}
    for key, values in totals.items():
        column = IntegerField() if key == "open_assignments" else _HOUR_FIELD
        annotations[key] = Case(*(When(pk=pk, then=Value(value)) for pk, value in values.items()), output_field=column)
    return allowed.filter(pk__in=ids).annotate(**annotations)


def _labels(_key, raw_ids, viewer_id, _locale):
    allowed = _allowed(viewer_id).filter(pk__in=raw_ids).only("id", "first_name", "last_name", "display_name")
    return {person.pk: (calendar.label(person)["name"], None) for person in allowed}


class _AvailabilityFilters(PzFilterBackend):
    def _read(self, key, value, plane):
        if key in ("calendar_id", "calendar_id__exact", "calendar_id__in"):
            return uuid_condition("pk", key.removeprefix("calendar_id"), value, self.user_id)
        if key not in self.ignored:
            self.ignored.append(key)
        return None


def apply_filter(rows, tree, viewer_id):
    backend = _AvailabilityFilters(viewer_id)
    view = SimpleNamespace(filterset_class=IssueFilterSet)
    try:
        filtered = backend.filter_queryset(None, rows, view, filter_data=tree)
    except ValidationError as error:
        raise Invalid("invalid_filter", error.detail) from None
    return filtered, backend.ignored


def format_rows(rows, _viewer_id):
    return [
        {
            "id": person.pk,
            "kind": "availability",
            "name": calendar.label(person)["name"],
            "booked_hours": str(person.booked_hours),
            "free_hours": str(person.free_hours),
            "open_assignments": person.open_assignments,
        }
        for person in rows.only("id", "first_name", "last_name", "display_name")
    ]


scoped.register_source("availability", visible_availability)
sources.register(
    "availability",
    groups={"calendar_id": GroupDef(lambda rows, alias: rows.annotate(**{alias: F("pk")}))},
    measures={
        key: MeasureDef(lambda *_, key=key: F(key), unit=unit, label_key=f"dashboards.measure.{key}")
        for key, unit in (("booked_hours", "hours"), ("free_hours", "hours"), ("open_assignments", None))
    },
    labels=_labels,
    apply_filter=apply_filter,
    custom_fields=False,
    format_rows=format_rows,
    order_by=("display_name", "pk"),
)
