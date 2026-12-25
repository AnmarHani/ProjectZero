# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""One row per readable project budget. Rates and expense notes stay in the project's settings."""

from types import SimpleNamespace

from django.db.models import F
from rest_framework.exceptions import ValidationError

from projectzero.core.errors import Invalid
from projectzero.ins import source_work_items, sources
from projectzero.ins.source_filters import DATE_LOOKUPS, UUID_LOOKUPS, date_condition, uuid_condition
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org.access import scoped
from projectzero.proj import budgets
from plane.utils.filters import IssueFilterSet


class _BudgetFilters(PzFilterBackend):
    def _read(self, key, value, plane):
        if key.startswith("project_id") and key.removeprefix("project_id") in UUID_LOOKUPS:
            return uuid_condition("project_id", key.removeprefix("project_id"), value, self.user_id)
        if key.startswith("budget_updated_at") and key.removeprefix("budget_updated_at") in DATE_LOOKUPS:
            return date_condition("updated_at", key.removeprefix("budget_updated_at"), value, instants=True)
        if key.startswith("client"):
            return super()._read(key, value, plane)
        if key not in self.ignored:
            self.ignored.append(key)
        return None


def apply_filter(rows, tree, viewer_id):
    backend = _BudgetFilters(viewer_id)
    try:
        filtered = backend.filter_queryset(
            None, rows, SimpleNamespace(filterset_class=IssueFilterSet), filter_data=tree
        )
    except ValidationError as error:
        raise Invalid("invalid_filter", error.detail) from None
    return filtered, backend.ignored


def format_rows(rows, _viewer_id):
    return [
        {
            "id": row.pk,
            "kind": "project_budget",
            "project_id": row.project_id,
            "project_identifier": row.project.identifier,
            "name": row.project.name,
            "currency": row.currency,
            "budget_amount": str(row.amount),
            "spent_amount": str(row.labor_total + row.expense_total),
            "unpriced_entries": row.unpriced_entries,
        }
        for row in rows.select_related("project")
    ]


scoped.register_source("project_budgets", budgets.visible_budgets)
sources.register(
    "project_budgets",
    groups={
        "project_id": GroupDef(lambda qs, alias: qs.annotate(**{alias: F("project_id")})),
        "client": GroupDef(lambda qs, alias: qs.annotate(**{alias: F("project__pz_clients__client_id")})),
    },
    dates={"budget_updated_at": DateDef(lambda: F("updated_at"), instants=True)},
    measures={
        "budget_amount": MeasureDef(lambda *_: F("amount"), label_key="dashboards.measure.budget_amount", money=True),
        "spent_amount": MeasureDef(
            lambda *_: F("expense_total") + F("labor_total"), label_key="dashboards.measure.spent_amount", money=True
        ),
        "expense_amount": MeasureDef(
            lambda *_: F("expense_total"), label_key="dashboards.measure.expense_amount", money=True
        ),
        "unpriced_entries": MeasureDef(
            lambda *_: F("unpriced_entries"), label_key="dashboards.measure.unpriced_entries"
        ),
    },
    labels=source_work_items.labels,
    apply_filter=apply_filter,
    custom_fields=False,
    format_rows=format_rows,
    order_by=("project__name", "pk"),
)
