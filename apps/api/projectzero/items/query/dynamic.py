# SPDX-License-Identifier: AGPL-3.0-only

"""Values of a filter that are worked out when the query runs: relative dates and the people `@me` and
`@my_department` stand for. A day is a day of the organization's time zone."""

import calendar
import re
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Q
from django.utils import timezone

from projectzero.core.models import OrgSettings
from projectzero.org import departments

ME, MY_DEPARTMENT = "@me", "@my_department"
TOKENS = frozenset((ME, MY_DEPARTMENT))
_SPAN = re.compile(r"(past|next):([1-9]\d{0,2}):([dwm])")
_THIS = re.compile(r"this:([mqy])")
_DAY = timedelta(days=1)


def days(word):
    """`(first, last)`, both included, for a relative word; None for an open end. ValueError for anything else."""
    today = timezone.localdate(timezone=zone())
    match word:
        case "today":
            return today, today
        case "yesterday":
            return today - _DAY, today - _DAY
        case "tomorrow":
            return today + _DAY, today + _DAY
        case "before_today":
            return None, today - _DAY
        case "after_today":
            return today + _DAY, None
    word = word if isinstance(word, str) else ""
    if span := _SPAN.fullmatch(word):
        count = int(span[2]) * (1 if span[1] == "next" else -1)
        other = months_from(today, count) if span[3] == "m" else today + _DAY * count * (7 if span[3] == "w" else 1)
        return (other, today) if span[1] == "past" else (today, other)
    if word == "this:w":
        first = today - _DAY * ((today.weekday() - OrgSettings.get().week_starts) % 7)
        return first, first + _DAY * 6
    if this := _THIS.fullmatch(word):
        months = {"m": 1, "q": 3, "y": 12}[this[1]]
        first = today.replace(month=(today.month - 1) // months * months + 1, day=1)
        return first, months_from(first, months) - _DAY
    raise ValueError(word)


def within(column, first, last, *, instants):
    """The days from `first` to `last` as a `Q` on a column, an end that is None left open. On a date-and-time column
    they are the instants from the start of the first day to the start of the day after the last."""
    if instants:
        start, end = (day and datetime.combine(day, time(), zone()) for day in (first, last and last + _DAY))
        bounds = {f"{column}__gte": start, f"{column}__lt": end}
    else:
        bounds = {f"{column}__gte": first, f"{column}__lte": last}
    return Q(**{lookup: value for lookup, value in bounds.items() if value is not None})


def people(ids, user_id):
    """The IDs with `@me` and `@my_department` replaced by the people they stand for."""
    found = []
    for id in ids:
        if id == ME:
            found.append(user_id)
        elif id == MY_DEPARTMENT:
            found.extend(departments.colleague_ids(user_id))
        else:
            found.append(id)
    return found


def zone():
    return ZoneInfo(OrgSettings.get().timezone)


def months_from(day, count):
    """The same day `count` months later or earlier, or the last day of that month when it is shorter."""
    year, month = divmod(day.year * 12 + day.month - 1 + count, 12)
    return day.replace(year=year, month=month + 1, day=min(day.day, calendar.monthrange(year, month + 1)[1]))
