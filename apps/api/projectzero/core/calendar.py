# SPDX-License-Identifier: AGPL-3.0-only

"""The organization's working days and holidays.

The organization's calendar starts with Sunday to Thursday, 09:00 to 17:00,
and an admin confirms or changes it on the General page. `working_week()` is what templates and formulas count
working days with. The time targets of requests and approvals, and the closing of a resolved request, count on the
calendar of the department, or on the organization's while the department has none.

    week = calendar.working_week()
    week.is_working_day(date(2026, 12, 21))
"""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.postgres.aggregates import ArrayAgg
from django.db import transaction
from django.utils import timezone

from projectzero.core import audit
from projectzero.core.calendar_models import DAYS, Calendar, Holiday
from projectzero.core.errors import Invalid
from projectzero.core.models import OrgSettings

MONDAY, SUNDAY = 0, 6
SUNDAY_TO_THURSDAY = (6, 0, 1, 2, 3)
HOURS = [["09:00", "17:00"]]
MAX_HOLIDAYS = 400
MAX_NAME = 100
# The years a template may give a date in; a holiday outside them is a slip.
FIRST_YEAR, LAST_YEAR = 2000, 2100

audit.register_action("settings.working_days", "organization", keys=("week_starts", "working_days", "holidays"))


@dataclass(frozen=True)
class WorkingWeek:
    """The days that are worked, Monday being 0, the holidays, and the first day of the week."""

    workdays: frozenset
    holidays: frozenset
    week_starts: int = SUNDAY

    def is_working_day(self, day):
        return day.weekday() in self.workdays and day not in self.holidays


def org_calendar():
    """The organization's calendar, made the first time anybody asks for it."""
    settings = OrgSettings.get()
    if settings.default_calendar_id:
        return settings.default_calendar
    with transaction.atomic():
        settings = OrgSettings.objects.select_for_update().get(id=settings.id)
        if settings.default_calendar_id is None:
            settings.default_calendar = Calendar.objects.create(
                name_en="Working days", name_ar="أيام العمل", timezone=settings.timezone, week=_week(SUNDAY_TO_THURSDAY)
            )
            settings.save(update_fields=["default_calendar", "updated_at"])
        return settings.default_calendar


def calendars_of(ids):
    """The calendar for each of these ids. The organization's stands in for an id that is None or no longer there."""
    ids = set(ids)
    rows = Calendar.objects.annotate(holiday_dates=ArrayAgg("holidays__on_date")).in_bulk(ids - {None})
    found = {id: calendar for id, calendar in rows.items() if _workdays(calendar.week)}
    if missing := ids - found.keys():
        own = org_calendar()
        own.holiday_dates = set(own.holidays.values_list("on_date", flat=True))
        found.update(dict.fromkeys(missing, own))
    return found


def working_week():
    settings = OrgSettings.get()
    calendar = org_calendar()
    holidays = frozenset(calendar.holidays.values_list("on_date", flat=True))
    return WorkingWeek(_workdays(calendar.week), holidays, settings.week_starts)


def minutes_by_weekday():
    """The minutes worked on each day of the week in the organization's calendar, Monday first."""

    def length(start, stop):
        return (int(stop[:2]) - int(start[:2])) * 60 + int(stop[3:]) - int(start[3:])

    return [sum(length(*hours) for hours in day) for day in org_calendar().week[:DAYS]]


def minutes_a_day():
    """What "1d" means where people write how long something takes: the usual working day."""
    worked = [minutes for minutes in minutes_by_weekday() if minutes]
    return round(sum(worked) / len(worked)) if worked else 8 * 60


def read():
    """What the settings page shows: `{week_starts, working_days, holidays: [{on, name: {en, ar}}], confirmed}`."""
    settings = OrgSettings.get()
    return {
        "week_starts": settings.week_starts,
        **days_of(org_calendar()),
        "confirmed": settings.working_days_confirmed_at is not None,
    }


def days_of(calendar):
    """`{working_days, holidays: [{on, name: {en, ar}}]}` of one calendar."""
    return {
        "working_days": sorted(_workdays(calendar.week)),
        "holidays": [
            {"on": one.on_date.isoformat(), "name": {"en": one.name_en, "ar": one.name_ar}}
            for one in calendar.holidays.order_by("on_date")
        ],
    }


def update(actor, week_starts, working_days, holidays):
    """Sets the organization's working days, holidays and first day of the week, and marks them as confirmed."""
    with transaction.atomic():
        calendar = org_calendar()
        settings = OrgSettings.objects.select_for_update().get(id=OrgSettings.get().id)
        calendar = Calendar.objects.select_for_update().get(id=calendar.id)
        before, after = set_days(calendar, working_days, holidays)
        before["week_starts"], after["week_starts"] = settings.week_starts, week_starts
        settings.week_starts = week_starts
        settings.working_days_confirmed_at = timezone.now()
        settings.save(update_fields=["week_starts", "working_days_confirmed_at", "updated_at"])
        changed = {key for key in before if before[key] != after[key]}
        if changed:
            audit.record(
                "settings.working_days",
                actor=actor,
                target_id=settings.id,
                before={key: before[key] for key in changed},
                after={key: after[key] for key in changed},
            )
    return read()


def set_days(calendar, working_days, holidays):
    """Gives a calendar that the caller has locked these working days and holidays, and says what they were before.

    `holidays` is the whole list, `[{"on": date, "name": {"en", "ar"}}]`: a holiday that is left out is removed.
    The hours of a day that stays a working day are kept. Returns `({working_days, holidays}, the same after)`.
    """
    holidays = _clean(working_days, holidays)
    before = _summary(calendar)
    calendar.week = [
        (calendar.week[day] if day < len(calendar.week) and calendar.week[day] else HOURS)
        if day in working_days
        else []
        for day in range(DAYS)
    ]
    calendar.save(update_fields=["week", "updated_at"])
    _replace_holidays(calendar, holidays)
    return before, _summary(calendar)


def _summary(calendar):
    return {
        "working_days": sorted(_workdays(calendar.week)),
        "holidays": sorted(day.isoformat() for day in calendar.holidays.values_list("on_date", flat=True)),
    }


def _week(workdays):
    return [HOURS if day in workdays else [] for day in range(DAYS)]


def _workdays(week):
    return frozenset(day for day, hours in enumerate(week[:DAYS]) if hours)


def _clean(working_days, holidays):
    """The holidays by date, after the checks that a form cannot make by itself."""
    if not working_days:
        raise Invalid("no_working_days", message_key="working_days.errors.no_working_days")
    if len(holidays) > MAX_HOLIDAYS:
        raise Invalid("too_many_holidays", {"limit": MAX_HOLIDAYS}, message_key="working_days.errors.too_many_holidays")
    by_date = {}
    for position, holiday in enumerate(holidays):
        day = holiday["on"]
        name = {language: " ".join(holiday["name"].get(language, "").split()) for language in ("en", "ar")}
        where = {"position": position, "date": day.isoformat()}
        if not FIRST_YEAR <= day.year <= LAST_YEAR:
            raise Invalid("holiday_outside_years", where, message_key="working_days.errors.holiday_outside_years")
        if day in by_date:
            raise Invalid("holiday_twice", where, message_key="working_days.errors.holiday_twice")
        if not name["en"] and not name["ar"]:
            raise Invalid("holiday_needs_name", where, message_key="working_days.errors.holiday_needs_name")
        if max(len(name["en"]), len(name["ar"])) > MAX_NAME:
            raise Invalid(
                "holiday_name_too_long", {**where, "limit": MAX_NAME}, message_key="working_days.errors.name_too_long"
            )
        by_date[day] = name
    return by_date


def _replace_holidays(calendar, holidays):
    kept = {one.on_date: one for one in calendar.holidays.all()}
    calendar.holidays.exclude(on_date__in=list(holidays)).delete()
    for day, name in holidays.items():
        one = kept.get(day)
        if one is None:
            Holiday.objects.create(calendar=calendar, on_date=day, name_en=name["en"], name_ar=name["ar"])
        elif (one.name_en, one.name_ar) != (name["en"], name["ar"]):
            one.name_en, one.name_ar = name["en"], name["ar"]
            one.save(update_fields=["name_en", "name_ar", "updated_at"])


def _intervals(start, calendar, until=None):
    """Work in local dates and count elapsed time in UTC, including across a clock change."""
    if len(calendar.week) != DAYS or not any(start < stop for day in calendar.week for start, stop in day):
        raise ValueError("A working calendar must have at least one interval per week")
    zone = ZoneInfo(calendar.timezone)
    day = start.astimezone(zone).date()
    last = until.astimezone(zone).date() if until else None
    holidays = _holiday_dates(calendar)
    while last is None or day <= last:
        if day not in holidays:
            for times in calendar.week[day.weekday()]:
                left, right = (datetime.combine(day, time.fromisoformat(t), zone).astimezone(UTC) for t in times)
                left, right = max(start, left), min(until, right) if until else right
                if left < right:
                    yield left, right
        day += timedelta(days=1)


def _holiday_dates(calendar):
    found = getattr(calendar, "holiday_dates", None)
    return {holiday.on_date for holiday in calendar.holidays.all()} if found is None else found


def add_working_days(start, days, calendar):
    """The same time of day, `days` working days after `start`, in the calendar's time zone."""
    zone = ZoneInfo(calendar.timezone)
    local, workdays, holidays = start.astimezone(zone), _workdays(calendar.week), _holiday_dates(calendar)
    if not workdays:
        raise ValueError("A working calendar must have at least one working day")
    day = local.date()
    while days:
        day += timedelta(days=1)
        if day.weekday() in workdays and day not in holidays:
            days -= 1
    return datetime.combine(day, local.time(), zone)


def add_working_time(start, minutes, calendar):
    """Add working minutes in the calendar's time zone, or elapsed minutes without a calendar."""
    remaining = timedelta(minutes=minutes)
    if calendar is None or not minutes:
        return start + remaining
    for left, right in _intervals(start, calendar):
        if remaining <= right - left:
            return left + remaining
        remaining -= right - left


def working_minutes_between(start, end, calendar):
    """Whole working minutes from start to end."""
    return working_duration_between(start, end, calendar) // timedelta(minutes=1)


def working_duration_between(start, end, calendar):
    """Exact working time, so pausing and resuming a clock never discards a fraction of a minute."""
    if end <= start:
        return timedelta()
    if calendar is None:
        return end - start
    return sum((right - left for left, right in _intervals(start, calendar, end)), timedelta())
