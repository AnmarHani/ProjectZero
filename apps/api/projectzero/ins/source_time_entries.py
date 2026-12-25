# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A time report counts completed entries, even when several belong to the same visible work item."""

from decimal import Decimal
from functools import cached_property
from types import SimpleNamespace

from django.db.models import DecimalField, F, Q, Value
from django.db.models.functions import Cast
from rest_framework.exceptions import ValidationError

from projectzero.core.errors import Invalid
from projectzero.ins import source_work_items, sources
from projectzero.ins.source_filters import DATE_LOOKUPS, UUID_LOOKUPS, date_condition, uuid_condition
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items import query
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org.access import scoped
from projectzero.proj.time_models import TimeEntry
from plane.db.models import User
from plane.utils.filters import IssueFilterSet


def visible_entries(viewer_id):
    items = scoped.work_items(viewer_id).queryset
    return TimeEntry.finished().filter(issue_id__in=items.values("pk"))


def _hours(_now, _viewer_id):
    # Divide as decimals and round only after aggregation, including for one-minute entries.
    return Cast(F("minutes"), DecimalField(max_digits=24, decimal_places=6)) / Value(Decimal("60"))


def _labels(key, ids, viewer_id, locale):
    if key == "user_id":
        people = User.objects.filter(pk__in=ids).values_list("id", "display_name")
        return {pk: (name, None) for pk, name in people}
    return source_work_items.labels(key, ids, viewer_id, locale)


class _EntryFilters(PzFilterBackend):
    """Evaluate the filter tree on entries. Matching one entry must not match its siblings on the same item."""

    @cached_property
    def _items(self):
        return scoped.work_items(self.user_id).queryset

    def _read(self, key, value, plane):
        if key.startswith("entry_date") and key.removeprefix("entry_date") in DATE_LOOKUPS:
            return date_condition("entry_date", key.removeprefix("entry_date"), value, instants=False)
        if key.startswith("user_id") and key.removeprefix("user_id") in UUID_LOOKUPS:
            return uuid_condition("user_id", key.removeprefix("user_id"), value, self.user_id, tokens=True)
        # A parent-item condition narrows by item ID, including inside mixed OR and NOT groups.
        matched, dropped = query.apply(self._items, {key: value}, self.user_id)
        if dropped:
            if key not in self.ignored:
                self.ignored.append(key)
            return None
        return Q(issue_id__in=matched.values("pk"))


def apply_filter(entries, tree, viewer_id):
    backend = _EntryFilters(viewer_id)
    view = SimpleNamespace(filterset_class=IssueFilterSet)
    try:
        filtered = backend.filter_queryset(None, entries, view, filter_data=tree)
    except ValidationError as error:
        raise Invalid("invalid_filter", error.detail) from None
    return filtered, backend.ignored


def format_rows(entries, _viewer_id):
    return [
        {
            "id": entry.id,
            "kind": "time_entry",
            "issue_id": entry.issue_id,
            "name": entry.issue.name,
            "sequence_id": entry.issue.sequence_id,
            "project_id": entry.issue.project_id,
            "project_identifier": entry.issue.project.identifier,
            "entry_date": entry.entry_date,
            "minutes": entry.minutes,
            "logged_by": {"id": entry.user_id, "display_name": entry.user.display_name},
        }
        for entry in entries.select_related("issue__project", "user").defer("note")
    ]


scoped.register_source("time_entries", visible_entries)
sources.register(
    "time_entries",
    groups={
        "user_id": GroupDef(lambda qs, alias: qs.annotate(**{alias: F("user_id")})),
        "project_id": GroupDef(lambda qs, alias: qs.annotate(**{alias: F("issue__project_id")})),
        "client": GroupDef(lambda qs, alias: qs.annotate(**{alias: F("issue__project__pz_clients__client_id")})),
    },
    dates={"entry_date": DateDef(lambda: F("entry_date"), instants=False)},
    measures={"logged_hours": MeasureDef(_hours, unit="hours", label_key="dashboards.measure.logged_hours")},
    labels=_labels,
    apply_filter=apply_filter,
    scope_notice=source_work_items.scope_notice,
    custom_fields=False,
    format_rows=format_rows,
    order_by=("-entry_date", "-created_at", "pk"),
)
