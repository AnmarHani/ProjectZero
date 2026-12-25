# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The viewer's current approval assignments, one per decision still waiting for them."""

from decimal import Decimal
from types import SimpleNamespace

from django.db.models import DecimalField, F, Value
from django.db.models.functions import Cast, Extract
from rest_framework.exceptions import ValidationError

from projectzero.core.errors import Invalid
from projectzero.ins import source_requests, sources
from projectzero.ins.source_filters import DATE_LOOKUPS, UUID_LOOKUPS, date_condition, uuid_condition
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org.access import scoped
from projectzero.req import approval_rows
from plane.utils.filters import IssueFilterSet


def _hours(now, _viewer_id):
    seconds = Extract(Value(now) - F("step__activated_at"), "epoch")
    return Cast(seconds, DecimalField(max_digits=24, decimal_places=6)) / Value(Decimal("3600"))


class _ApprovalFilters(PzFilterBackend):
    def _read(self, key, value, plane):
        if key.startswith("department") and key.removeprefix("department") in UUID_LOOKUPS:
            return uuid_condition("request__department_id", key.removeprefix("department"), value, self.user_id)
        if key.startswith("waiting_since") and key.removeprefix("waiting_since") in DATE_LOOKUPS:
            return date_condition("step__activated_at", key.removeprefix("waiting_since"), value, instants=True)
        if key not in self.ignored:
            self.ignored.append(key)
        return None


def apply_filter(rows, tree, viewer_id):
    backend = _ApprovalFilters(viewer_id)
    view = SimpleNamespace(filterset_class=IssueFilterSet)
    try:
        filtered = backend.filter_queryset(None, rows, view, filter_data=tree)
    except ValidationError as error:
        raise Invalid("invalid_filter", error.detail) from None
    return filtered, backend.ignored


def format_rows(assignments, viewer_id):
    return [
        {**row, "id": row["pz"]["assignment"]["id"], "kind": "request"}
        for row in approval_rows.of_waiting(assignments, viewer_id)
    ]


scoped.register_source("pending_approvals", approval_rows.waiting)
sources.register(
    "pending_approvals",
    groups={"department": GroupDef(lambda qs, alias: qs.annotate(**{alias: F("request__department_id")}))},
    dates={"waiting_since": DateDef(lambda: F("step__activated_at"), instants=True)},
    measures={"waiting_hours": MeasureDef(_hours, unit="hours", label_key="dashboards.measure.waiting_hours")},
    labels=source_requests.labels,
    apply_filter=apply_filter,
    custom_fields=False,
    format_rows=format_rows,
    order_by=("step__activated_at", "pk"),
)
