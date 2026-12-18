# SPDX-License-Identifier: AGPL-3.0-only

"""The organization's working days and holidays (FR-24.20, design 9.1 and 11.14).

There is one calendar for now, the organization's. It is made at first use with Sunday to Thursday, 09:00 to 17:00,
and an admin confirms or changes it on the General page. `working_week()` is what templates and formulas count
working days with; hours and a calendar per department come with the time targets.

    week = calendar.working_week()
    week.is_working_day(date(2026, 12, 21))
"""

from dataclasses import dataclass
from django.db import transaction
from django.utils import timezone

from orgdesk.core import audit
from orgdesk.core.calendar_models import DAYS, Calendar, Holiday
from orgdesk.core.errors import Invalid
from orgdesk.core.models import OrgSettings

MONDAY, SUNDAY = 0, 6
SUNDAY_TO_THURSDAY = (6, 0, 1, 2, 3)
HOURS = [["09:00", "17:00"]]
MAX_HOLIDAYS = 400
MAX_NAME = 100
# The years a template may give a date in (design 11.14); a holiday outside them is a slip.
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


def working_week():
    settings = OrgSettings.get()
    calendar = org_calendar()
    holidays = frozenset(calendar.holidays.values_list("on_date", flat=True))
    return WorkingWeek(_workdays(calendar.week), holidays, settings.week_starts)


def read():
    """What the settings page shows: `{week_starts, working_days, holidays: [{on, name: {en, ar}}], confirmed}`."""
    settings = OrgSettings.get()
    calendar = org_calendar()
    return {
        "week_starts": settings.week_starts,
        "working_days": sorted(_workdays(calendar.week)),
        "holidays": [
            {"on": one.on_date.isoformat(), "name": {"en": one.name_en, "ar": one.name_ar}}
            for one in calendar.holidays.order_by("on_date")
        ],
        "confirmed": settings.working_days_confirmed_at is not None,
    }


def update(actor, week_starts, working_days, holidays):
    """Sets the working days, the first day of the week and the holidays, and marks them as confirmed.

    `holidays` is the whole list, `[{"on": date, "name": {"en", "ar"}}]`: a holiday that is left out is removed.
    The hours of a day that stays a working day are kept.
    """
    holidays = _clean(working_days, holidays)
    with transaction.atomic():
        calendar = org_calendar()
        settings = OrgSettings.objects.select_for_update().get(id=OrgSettings.get().id)
        calendar = Calendar.objects.select_for_update().get(id=calendar.id)
        before = {
            "week_starts": settings.week_starts,
            "working_days": sorted(_workdays(calendar.week)),
            "holidays": sorted(day.isoformat() for day in calendar.holidays.values_list("on_date", flat=True)),
        }
        after = {
            "week_starts": week_starts,
            "working_days": sorted(set(working_days)),
            "holidays": sorted(day.isoformat() for day in holidays),
        }
        calendar.week = [
            (calendar.week[day] if day < len(calendar.week) and calendar.week[day] else HOURS)
            if day in working_days
            else []
            for day in range(DAYS)
        ]
        calendar.save(update_fields=["week", "updated_at"])
        _replace_holidays(calendar, holidays)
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
