# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Typed filter conditions shared by dashboard sources with their own people and dates."""

from django.db.models import Q

from projectzero.items import fields
from projectzero.items.query import conditions, dynamic

DATE_LOOKUPS = ("", "__exact", "__gte", "__lte", "__range", "__relative", "__isnull")
UUID_LOOKUPS = ("", "__exact", "__in", "__isnull")


def uuid_condition(column, suffix, raw, user_id, *, tokens=False):
    if suffix == "__isnull":
        return Q(**{f"{column}__isnull": _flag(raw)})
    if suffix == "__in":
        items = conditions.listed(raw)
        if not items or all(not str(part).strip() for part in items):
            raise conditions.Bad(conditions.VALUE)
        parsed = [
            part if tokens and part in dynamic.TOKENS else _clean_uuid(part) for part in items if str(part).strip()
        ]
        resolved = dynamic.people(parsed, user_id) if tokens else parsed
        return Q(**{f"{column}__in": resolved}) if resolved else Q(pk__in=[])
    if tokens and isinstance(raw, str) and raw in dynamic.TOKENS:
        resolved = dynamic.people([raw], user_id)
        return Q(**{f"{column}__in": resolved}) if resolved else Q(pk__in=[])
    return Q(**{column: _clean_uuid(raw)})


def date_condition(column, suffix, raw, *, instants):
    if suffix == "__isnull":
        return Q(**{f"{column}__isnull": _flag(raw)})
    first, last = date_bounds(suffix, raw)
    return dynamic.within(column, first, last, instants=instants)


def date_bounds(suffix, raw):
    """Inclusive local days of one date filter, independent of the column that will be compared."""
    if suffix == "__relative":
        first, last = conditions.relative(raw)
    elif suffix == "__range":
        parts = conditions.listed(raw)
        if len(parts) != 2:
            raise conditions.Bad(conditions.VALUE)
        first, last = _clean_date(parts[0]), _clean_date(parts[1])
    else:
        day = _clean_date(raw)
        first, last = {"__gte": (day, None), "__lte": (None, day)}.get(suffix, (day, day))
    return first, last


def _clean_uuid(raw):
    try:
        value = fields.clean("relation", raw)
    except fields.Bad:
        raise conditions.Bad(conditions.VALUE) from None
    if value is None:
        raise conditions.Bad(conditions.VALUE)
    return value


def _clean_date(raw):
    try:
        value = fields.clean("date", raw)
    except fields.Bad:
        raise conditions.Bad(conditions.VALUE) from None
    if value is None:
        raise conditions.Bad(conditions.VALUE)
    return value


def _flag(raw):
    if raw in (True, "true"):
        return True
    if raw in (False, "false"):
        return False
    raise conditions.Bad(conditions.VALUE)
