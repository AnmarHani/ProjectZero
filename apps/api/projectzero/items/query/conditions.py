# SPDX-License-Identifier: AGPL-3.0-only

"""Conditions on custom fields: the lookups that each type offers, and the `EXISTS` on the value table that each one
becomes. Which fields a person may filter by is decided by the caller."""

import re
from decimal import Decimal

from django.db.models import Exists, Q

from projectzero.items import fields, values
from projectzero.items.query import dynamic
from projectzero.org import access

KEY = re.compile(r"customproperty_([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})__([a-z]+)")
EFFORT = re.compile(r"effort__([a-z]+)")
_TEXT = ("exact", "icontains", "isnull")
_NUMBER = ("exact", "gt", "gte", "lt", "lte", "range", "isnull")
_DATE = ("exact", "gte", "lte", "range", "relative", "isnull")
_IDS = ("in", "isnull")
LOOKUPS = {
    "text": _TEXT,
    "link": _TEXT,
    "email": _TEXT,
    "phone": _TEXT,
    "long_text": ("icontains", "isnull"),
    **dict.fromkeys(("number", "money", "rating", "progress"), _NUMBER),
    "date": _DATE,
    "datetime": _DATE,
    **dict.fromkeys(("dropdown", "labels", "person", "people", "department", "relation"), _IDS),
    "checkbox": ("exact",),
    "file": ("isnull",),
    "files": ("isnull",),
}
# Plane's codes: a key that is no filter, and a value that does not fit it.
FIELD, VALUE = "invalid_filter_field", "invalid_filterset"


class Bad(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def condition(field, lookup, raw, user_id):
    """The `Q` of one condition on a field that the person may see.

    `isnull` asks whether the item has a value in the field's column: a formula that ended in an error keeps a row
    without one. On a field with several values, `in` means "has at least one of", so `not` around it means "has none
    of".
    """
    field_type = fields.stored_type(field.type, field.config)
    if lookup not in LOOKUPS.get(field_type, ()):
        raise Bad(FIELD)
    column, rows = values.COLUMNS[field_type], values.for_outer(field.id)
    if lookup == "isnull":
        has = Q(Exists(rows.filter(**{f"{column}__isnull": False})))
        return ~has if flag(raw) else has
    if field_type == "checkbox":
        # A box that was never ticked is not ticked.
        ticked = Q(Exists(rows.filter(value_bool=True)))
        return ticked if flag(raw) else ~ticked
    return Q(Exists(rows.filter(_where(field, field_type, column, lookup, raw, user_id))))


def on_effort(lookup, raw):
    """One condition on the time estimate, in hours, as people read it."""
    if lookup not in _NUMBER:
        raise Bad(FIELD)
    if lookup == "isnull":
        return Q(pz_effort__isnull=flag(raw))
    hours = _range(raw, "number") if lookup == "range" else (_clean("number", raw),)
    minutes = [round(Decimal(each) * 60) for each in hours]
    return Q(**{f"pz_effort__minutes__{lookup}": minutes if lookup == "range" else minutes[0]})


def listed(raw):
    """The values of `in` and `range`: a list, or one text with commas as Plane's web sends them."""
    return [str(each) for each in raw] if isinstance(raw, list) else str(raw).split(",")


def relative(raw):
    try:
        return dynamic.days(raw)
    except ValueError:
        raise Bad(VALUE) from None


def _where(field, field_type, column, lookup, raw, user_id):
    if lookup == "in":
        return Q(**{f"{column}__in": _ids(field, field_type, listed(raw), user_id)})
    if lookup == "icontains":
        return Q(value_text__icontains=_clean("long_text", raw))
    if field_type in ("date", "datetime"):
        if lookup == "relative":
            first, last = relative(raw)
        else:
            first, last = _range(raw, "date") if lookup == "range" else (_clean("date", raw),) * 2
            first, last = {"gte": (first, None), "lte": (None, last)}.get(lookup, (first, last))
        return dynamic.within(column, first, last, instants=field_type == "datetime")
    # A currency plays no part in a comparison: 10.00 is 10.
    kind = {"money": "number", "email": "text", "phone": "text"}.get(field_type, field_type)
    if lookup == "range":
        low, high = _range(raw, kind)
        return Q(**{f"{column}__gte": low, f"{column}__lte": high})
    return Q(**{f"{column}__{lookup}": _clean(kind, raw)})


def _ids(field, field_type, ids, user_id):
    if field_type in ("person", "people"):
        return dynamic.people([each if each in dynamic.TOKENS else _clean("person", each) for each in ids], user_id)
    if field_type == "department":
        return [_clean("department", each) for each in ids]
    if field_type == "relation":
        # An item that the person cannot open is matched like one that does not exist.
        return access.visible_issue_ids(user_id, [_clean("relation", each) for each in ids])
    # Archived options too: older values still hold them.
    options = [option.id for option in field.options.all()]
    return [_clean("dropdown", each, options) for each in ids]


def _range(raw, kind):
    parts = listed(raw)
    if len(parts) != 2:
        raise Bad(VALUE)
    return tuple(_clean(kind, part) for part in parts)


def _clean(kind, raw, options=()):
    try:
        value = fields.clean(kind, raw, options)
    except fields.Bad:
        raise Bad(VALUE) from None
    if value is None:
        raise Bad(VALUE)
    return value


def flag(raw):
    if raw in (True, "true"):
        return True
    if raw in (False, "false"):
        return False
    raise Bad(VALUE)
