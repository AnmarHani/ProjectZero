# SPDX-License-Identifier: AGPL-3.0-only

"""When something that repeats comes again.

A rule is `{"unit": "day" | "week" | "month" | "year", "every": 2}`. One for weeks has `days`, where 0 is Monday. One
for months or years has `day`, the day of the month it began with, so that the 31st comes back after a short month.
"""

from calendar import monthrange
from datetime import date, timedelta
from itertools import count

UNITS = ("day", "week", "month", "year")


def starting(rule, on):
    """The rule of something that comes for the first time on this date."""
    kept = {"unit": rule["unit"], "every": rule["every"]}
    if rule["unit"] == "week":
        return kept | {"days": sorted(set(rule.get("days") or [on.weekday()]))}
    if rule["unit"] in ("month", "year"):
        return kept | {"day": on.day}
    return kept


def next_date(rule, last, today, week_starts=0):
    """The first date after today that the rule gives, counted from the last one.

    The first day of the week decides which days belong together in "every 2 weeks on Sunday and Thursday"."""
    after = max(last, today)
    return next(found for found in _dates(rule, last, week_starts) if found > after)


def _dates(rule, last, week_starts):
    """`last` and all that follow, and for weeks also what came before it in its week."""
    every = rule["every"]
    if rule["unit"] == "day":
        return (last + timedelta(days=every * n) for n in count())
    if rule["unit"] == "week":
        first = last - timedelta(days=(last.weekday() - week_starts) % 7)
        days = sorted((day - week_starts) % 7 for day in rule["days"])
        return (first + timedelta(weeks=every * n, days=day) for n in count() for day in days)
    months = every * (12 if rule["unit"] == "year" else 1)
    return (_in_month(last.year * 12 + last.month - 1 + months * n, rule["day"]) for n in count())


def _in_month(number, day):
    year, month = number // 12, number % 12 + 1
    return date(year, month, min(day, monthrange(year, month)[1]))
