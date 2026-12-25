# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Report on booked time without publishing meeting contents or participant data."""

from decimal import Decimal
from types import SimpleNamespace

from django.db.models import Case, CharField, DecimalField, F, Q, Value, When
from django.db.models.functions import Cast, Extract
from rest_framework.exceptions import ValidationError

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.ins import sources
from projectzero.ins.source_filters import DATE_LOOKUPS, date_condition
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items import calendar
from projectzero.items.query import conditions
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org.access import scoped
from plane.utils.filters import IssueFilterSet


def _allowed(viewer_id):
    return {str(viewer_id), *(str(pk) for pk in calendar.shared_by(viewer_id).values_list("id", flat=True))}


def visible_meetings(viewer_id):
    return calendar.on_calendars(_allowed(viewer_id)).filter(cancelled_at=None).exclude(issue__state__group="cancelled")


def _hours(_now, _viewer_id):
    seconds = Extract(F("ends_at") - F("starts_at"), "epoch")
    return Cast(seconds, DecimalField(max_digits=24, decimal_places=6)) / Value(Decimal("3600"))


def _origin(qs, alias):
    origin = Case(When(source_event=None, then=Value("manual")), default=Value("calendly"), output_field=CharField())
    return qs.annotate(**{alias: origin})


def _labels(_key, values, _viewer_id, locale):
    return {key: (i18n.t("dashboards.meeting." + key, locale), None) for key in values}


class _CalendarFilters(PzFilterBackend):
    def _read(self, key, value, plane):
        if key.startswith("starts_at") and key.removeprefix("starts_at") in DATE_LOOKUPS:
            return date_condition("starts_at", key.removeprefix("starts_at"), value, instants=True)
        if key in ("calendar_id", "calendar_id__exact", "calendar_id__in"):
            selected = set(conditions.listed(value)) & _allowed(self.user_id)
            if not selected:
                return Q(pk__in=[])
            return Q(pk__in=calendar.on_calendars(selected).values("pk"))
        if key not in self.ignored:
            self.ignored.append(key)
        return None


def apply_filter(rows, tree, viewer_id):
    backend = _CalendarFilters(viewer_id)
    view = SimpleNamespace(filterset_class=IssueFilterSet)
    try:
        filtered = backend.filter_queryset(None, rows, view, filter_data=tree)
    except ValidationError as error:
        raise Invalid("invalid_filter", error.detail) from None
    return filtered, backend.ignored


def format_rows(rows, _viewer_id):
    return [
        {"id": pk, "kind": "meeting", "starts_at": start, "ends_at": end}
        for pk, start, end in rows.values_list("pk", "starts_at", "ends_at")
    ]


scoped.register_source("meetings", visible_meetings)
sources.register(
    "meetings",
    groups={"meeting_origin": GroupDef(_origin, key_type="str")},
    dates={"starts_at": DateDef(lambda: F("starts_at"), instants=True)},
    measures={"meeting_hours": MeasureDef(_hours, unit="hours", label_key="dashboards.measure.meeting_hours")},
    labels=_labels,
    apply_filter=apply_filter,
    custom_fields=False,
    format_rows=format_rows,
    order_by=("starts_at", "pk"),
)
