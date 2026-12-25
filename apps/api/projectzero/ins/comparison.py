# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The days that a widget counts and those it is compared with, always over the same scoped and filtered rows."""

from decimal import Decimal

from projectzero.core import i18n
from projectzero.ins import buckets


def dated(rows, plan, key):
    """Bucket instants in organization time, leaving plain dates unchanged."""
    zone, week_starts = buckets.settings_clock()
    date = plan.source.dates[key]
    day = buckets.truncate(date.expression(), "day", instants=date.instants, zone=zone, week_starts=week_starts)
    return rows.alias(_pz_day=day)


def within(rows, plan, key, first, last):
    """Both ends are included."""
    return dated(rows, plan, key).filter(_pz_day__range=(first, last))


def described(window, total):
    """The two periods of a comparison and what changed between them, before the changes are worked out."""
    return {
        "date_key": window.key,
        "days": (window.last - window.first).days + 1,
        "current": _ends(window.first, window.last),
        "previous": _ends(*window.before) | {"total": total},
    }


def _ends(first, last):
    return {"from": first.isoformat(), "to": last.isoformat()}


def _change(current, previous):
    if current is None or previous is None:
        return {"absolute": None, "relative": None}
    base = Decimal(previous)
    delta = Decimal(current) - base
    # Use the magnitude of a negative baseline so a rise always has a positive sign.
    return {"absolute": f"{delta:f}", "relative": f"{delta / abs(base):.8f}" if base else None}


def changes(current, previous, combined):
    if combined:
        return [_change(current["combined"], previous["combined"])]
    return [_change(now, before) for now, before in zip(current["values"], previous["values"], strict=True)]


def date_label(comparison, locale):
    return i18n.t("dashboards_pdf.key." + comparison["date_key"], locale)


def range_label(window):
    return f"{window['from']} – {window['to']}"
