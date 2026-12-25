# SPDX-License-Identifier: AGPL-3.0-only

"""Time buckets for dashboard cards.

A date-and-time column is cut in the organization's time zone (`OrgSettings.get().timezone`); a plain date is cut as it
is. The first day of a week comes from `OrgSettings.get().week_starts` (Monday = 0, Sunday = 6), so everyone reads the
same weekly totals. The key of every bucket is its first calendar day in ISO form, such as `"2027-01-04"`.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.db.models import DateField, DateTimeField, ExpressionWrapper, Value
from django.db.models.functions import Cast, TruncDate, TruncMonth, TruncQuarter, TruncWeek, TruncYear

from projectzero.core.models import OrgSettings
from projectzero.items.query.dynamic import months_from

_SIMPLE = {
    "month": TruncMonth,
    "quarter": TruncQuarter,
    "year": TruncYear,
}


def settings_clock():
    """`(ZoneInfo, week_starts)` from organization settings, Monday being 0."""
    org = OrgSettings.get()
    return ZoneInfo(org.timezone), org.week_starts


def truncate(expression, bucket, *, instants, zone=None, week_starts=None):
    """ORM expression returning the first `date` of `bucket` for `expression`, or NULL when `expression` is NULL."""
    if zone is None or week_starts is None:
        default_zone, default_week_starts = settings_clock()
        zone = zone or default_zone
        week_starts = default_week_starts if week_starts is None else week_starts

    local_day = TruncDate(expression, tzinfo=zone) if instants else expression
    if bucket == "day":
        return local_day if instants else Cast(local_day, output_field=DateField())
    if bucket in _SIMPLE:
        return _SIMPLE[bucket](local_day, output_field=DateField())
    if bucket == "week":
        if week_starts == 0:
            return TruncWeek(local_day, output_field=DateField())
        # Postgres `date_trunc('week', ...)` starts on Monday (0). Shift back by `week_starts` days, snap to Monday,
        # then shift forward by `week_starts` days so the bucket starts on `week_starts`.
        shift = Value(timedelta(days=week_starts))
        shifted = ExpressionWrapper(local_day - shift, output_field=DateTimeField())
        snapped = TruncWeek(shifted, output_field=DateTimeField())
        return Cast(ExpressionWrapper(snapped + shift, output_field=DateTimeField()), output_field=DateField())
    raise ValueError(f"Unknown bucket: {bucket!r}")


def starts(first, last, bucket, week_starts, *, most):
    """The first day of every bucket from `first` to `last`, or None when there are more than `most`."""
    day = {
        "day": first,
        "week": first - timedelta(days=(first.weekday() - week_starts) % 7),
        "month": first.replace(day=1),
        "quarter": first.replace(month=(first.month - 1) // 3 * 3 + 1, day=1),
        "year": first.replace(month=1, day=1),
    }[bucket]
    months = {"month": 1, "quarter": 3, "year": 12}.get(bucket)
    found = []
    while day <= last:
        if len(found) == most:
            return None
        found.append(day)
        day = months_from(day, months) if months else day + timedelta(days=7 if bucket == "week" else 1)
    return found


def back(day, bucket, steps):
    """The first day of the bucket that lies `steps` before the one starting on `day`."""
    months = {"month": 1, "quarter": 3, "year": 12}.get(bucket)
    return months_from(day, -months * steps) if months else day - timedelta(days=steps * (7 if bucket == "week" else 1))


def key_of(value):
    """`"2027-01-04"` for a bucket value, or None for an empty key."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)
