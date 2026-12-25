# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""One cycle membership per local day or one observed stay in a status, never guessed events."""

from datetime import date
from decimal import Decimal
from functools import cached_property
from itertools import pairwise
from types import SimpleNamespace

from django.db.models import Case, DecimalField, Exists, F, OuterRef, Q, Value, When
from django.db.models.functions import Cast, Coalesce, Extract, Least
from rest_framework.exceptions import ValidationError

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.ins import buckets, compile, source_work_items, sources
from projectzero.ins.history_models import CycleDay, HistoryStart, StatusInterval
from projectzero.ins.source_filters import DATE_LOOKUPS, UUID_LOOKUPS, date_bounds, date_condition, uuid_condition
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items import query
from projectzero.items.query import conditions, tree
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org.access import scoped
from plane.db.models import Cycle, State
from plane.utils.filters import IssueFilterSet

DECIMAL = DecimalField(max_digits=24, decimal_places=6)


def _visible(model, viewer_id):
    # Check both the current item and its original project, including in drills and exports.
    items = scoped.work_items(viewer_id).queryset
    return model.objects.filter(issue_id__in=items.values("pk"), project_id=F("issue__project_id"))


def visible_cycles(viewer_id):
    cycles = Cycle.objects.filter(pk=OuterRef("cycle_id"), project_id=OuterRef("project_id"))
    return _visible(CycleDay, viewer_id).filter(Exists(cycles))


def visible_statuses(viewer_id):
    # Never surface the name or identifier of a removed state or one in another project.
    states = State.objects.filter(pk=OuterRef("state_id"), project_id=OuterRef("project_id"))
    return _visible(StatusInterval, viewer_id).annotate(visible_status=Case(When(Exists(states), then=F("state_id"))))


def coverage(locale):
    start = HistoryStart.objects.values_list("started_at", flat=True).first()
    if start is None:
        return None
    zone, _ = buckets.settings_clock()
    local = start.astimezone(zone)
    return {
        "first_day": local.date().isoformat(),
        "note": i18n.t("dashboards.history.since", locale, start=local.strftime("%Y-%m-%d %H:%M:%S"), zone=str(zone)),
    }


def _day_range(suffix, raw):
    # Neither history date is nullable. Ordinals give a safe exclusive end even for the last calendar day.
    if suffix == "__isnull":
        return range(0) if conditions.flag(raw) else range(1, date.max.toordinal() + 1)
    lower, upper = date_bounds(suffix, raw)
    return range((lower or date.min).toordinal(), (upper or date.max).toordinal() + 1)


def _possible_days(node, days, spans, ignored, negate=False):
    """Project a validated filter onto its date axis. A dropped branch has no effect, even inside NOT."""
    if op := tree.operator(node):
        if op.lower() == "not":
            return _possible_days(node[op], days, spans, ignored, not negate)
        union = (op.lower() == "or") != negate
        children = [_possible_days(child, days, spans, ignored, negate) for child in node[op]]
        parts = [child for child in children if child is not None]
    else:
        # A leaf joins keys with AND. Push negation down so that both a non-date condition and its
        # opposite can match a row on any day. The scoped query determines which rows actually match.
        union = negate
        parts = []
        for key in node:
            if key in ignored:
                continue
            span = spans.get((id(node), key))
            parts.append(days if span is None else {day for day in days if (day in span) != negate})
    if not parts:
        return None
    return (set.union if union else set.intersection)(*parts)


def recorded_days(source, history, filters, ignored, now):
    """Evaluate one day per interval between filter boundaries, independent of the length of the history."""
    first = date.fromisoformat(history["first_day"]).toordinal()
    stop = now.astimezone(buckets.settings_clock()[0]).date().toordinal() + 1
    key = "snapshot_day" if source == "cycle_history" else "entered_at"
    boundaries = {1, first, stop}
    spans = {}
    for saved in filters:
        for _, leaf, condition, raw in tree.conditions(saved):
            if condition.split("__")[0] != key:
                continue
            span = _day_range(condition.removeprefix(key), raw)
            spans[id(leaf), condition] = span
            boundaries.update((span.start, span.stop))
    selected = _possible_days({"and": filters}, boundaries, spans, ignored)
    if selected is None:
        selected = boundaries
    periods = [range(a, b) for a, b in pairwise(sorted(boundaries)) if first <= a < stop and a in selected]
    if not periods and any(1 <= day < first for day in selected):
        raise compile.CardProblem("history_unavailable")
    return periods


def display_history(result, checked, history, filters, now):
    """Only fill in empty cycle days selected by the filters and covered by the recording."""
    result["history"] = history
    if result["kind"] == "calendar":
        filters = [*filters, {checked["date_key"] + "__range": [result["from"], result["to"]]}]
    periods = recorded_days(checked["source"], history, filters, result["ignored"], now)
    if (
        result["kind"] != "line"
        or not result["groups"]
        or result["truncated"]
        or checked["group_by"] != {"key": "snapshot_day", "bucket": "day"}
        or checked["sort"] != "label"
        or checked["combine"]
        or any(m["fn"] not in ("count", "sum") for m in checked["measures"])
    ):
        return
    existing = {group["key"]: group for group in result["groups"]}
    if sum(map(len, periods)) > compile.MAX_GROUPS:
        return
    empty = [0 if m["fn"] == "count" else "0" for m in checked["measures"]]
    for period in periods:
        for ordinal in period:
            day = date.fromordinal(ordinal).isoformat()
            existing.setdefault(
                day, {"key": day, "label": day, "color": None, "values": empty, "combined": None, "empty_count": 0}
            )
    result["groups"] = [existing[day] for day in sorted(existing)]


def _hours(now, _viewer_id):
    until = Least(Coalesce(F("left_at"), Value(now)), Value(now))
    seconds = Extract(until - F("entered_at"), "epoch")
    return Cast(seconds, DECIMAL) / Value(Decimal("3600"))


def _completed(_now, _viewer_id):
    return Case(When(completed=True, then=Value(Decimal("1"))), default=Value(Decimal("0")), output_field=DECIMAL)


class _Filters(PzFilterBackend):
    @cached_property
    def _items(self):
        return scoped.work_items(self.user_id).queryset

    def _read(self, key, value, plane):
        day = "snapshot_day" if self.cycles else "entered_at"
        if key.startswith(day) and key.removeprefix(day) in DATE_LOOKUPS:
            return date_condition(day, key.removeprefix(day), value, instants=not self.cycles)
        column = "cycle_id" if self.cycles else "state_id"
        if key.startswith(column) and key.removeprefix(column) in UUID_LOOKUPS:
            return uuid_condition(
                column if self.cycles else "visible_status", key.removeprefix(column), value, self.user_id
            )
        # Other dashboard filters describe the item as the reader can see it today, with field access rechecked.
        if key.startswith(("entry_date", "user_id", "snapshot_day", "entered_at")):
            raise conditions.Bad(conditions.FIELD)
        matched, dropped = query.apply(self._items, {key: value}, self.user_id)
        if dropped:
            if key not in self.ignored:
                self.ignored.append(key)
            return None
        return Q(issue_id__in=matched.values("pk"))


def apply_filter(rows, tree, viewer_id):
    backend = _Filters(viewer_id)
    backend.cycles = rows.model is CycleDay
    try:
        view = SimpleNamespace(filterset_class=IssueFilterSet)
        filtered = backend.filter_queryset(None, rows, view, filter_data=tree)
    except ValidationError as error:
        raise Invalid("invalid_filter", error.detail) from None
    return filtered, backend.ignored


def format_rows(rows, viewer_id):
    cycles = rows.model is CycleDay
    entries = list(rows.select_related("issue__project"))
    key = "cycle_id" if cycles else "state_id"
    ids = [row.cycle_id if cycles else row.visible_status for row in entries]
    labels = source_work_items.labels(key, ids, viewer_id, i18n.current_locale())
    return [
        {
            "id": row.pk,
            "issue_id": row.issue_id,
            "project_id": row.project_id,
            "project_identifier": row.issue.project.identifier,
            "name": row.issue.name,
            "sequence_id": row.issue.sequence_id,
            "history_label": labels.get(pk, (None,))[0],
            **(
                {"kind": "cycle_day", "snapshot_day": row.snapshot_day, "completed": row.completed}
                if cycles
                else {"kind": "status_interval", "entered_at": row.entered_at, "left_at": row.left_at}
            ),
        }
        for row, pk in zip(entries, ids, strict=True)
    ]


def _column(key):
    return GroupDef(lambda qs, alias: qs.annotate(**{alias: F(key)}))


def _register(name, groups, dates, measures, order):
    sources.register(
        name,
        groups={**groups, "project_id": _column("project_id")},
        dates=dates,
        measures=measures,
        labels=source_work_items.labels,
        apply_filter=apply_filter,
        scope_notice=source_work_items.scope_notice,
        custom_fields=False,
        format_rows=format_rows,
        order_by=(order, "pk"),
    )


scoped.register_source("cycle_history", visible_cycles)
scoped.register_source("status_history", visible_statuses)
_register(
    "cycle_history",
    {"cycle_id": _column("cycle_id")},
    {"snapshot_day": DateDef(lambda: F("snapshot_day"), instants=False)},
    {"completed_days": MeasureDef(_completed, label_key="dashboards.measure.completed_days")},
    "-snapshot_day",
)
_register(
    "status_history",
    {"state_id": _column("visible_status")},
    {"entered_at": DateDef(lambda: F("entered_at"), instants=True)},
    {"status_hours": MeasureDef(_hours, unit="hours", label_key="dashboards.measure.status_hours")},
    "-entered_at",
)
