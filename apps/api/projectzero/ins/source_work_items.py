# SPDX-License-Identifier: AGPL-3.0-only

"""Work-items source for the dashboard card compiler."""

from decimal import Decimal
from uuid import UUID

from django.db.models import (
    Count,
    OuterRef,
    Subquery,
    Sum,
    Case,
    DateTimeField,
    DecimalField,
    ExpressionWrapper,
    F,
    FilteredRelation,
    Q,
    Value,
    When,
)
from django.db.models.functions import Cast, Coalesce, Extract

from projectzero.core import i18n
from projectzero.core.permissions import PROJECT, PROJECT_READ
from projectzero.ins import buckets, sources
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items import query, second_names, status_sets
from projectzero.items.field_models import ItemType
from projectzero.items.query import tree
from projectzero.org import access, automation_account
from projectzero.proj.client_models import Client
from projectzero.proj.time_models import TimeEntry
from plane.db.models import Cycle, IssueType, Label, Module, Project, State

_DEC = DecimalField(max_digits=24, decimal_places=6)
# The colours that statuses and priorities have on every other screen, for a file; a screen has its own for each theme.
STATE_COLORS = {
    "backlog": "#60646C",
    "unstarted": "#60646C",
    "started": "#F59E0B",
    "blocked": "#C65D21",
    "completed": "#46A758",
    "cancelled": "#9AA4BC",
}
PRIORITY_COLORS = {"urgent": "#B11D1D", "high": "#C04614", "medium": "#B5740E", "low": "#2F62E0", "none": "#7D858F"}
NUMBER = r"^[0-9]{1,9}([.][0-9]{1,4})?$"


def _direct(field_name):
    def annotate(qs, alias):
        return qs.annotate(**{alias: F(field_name)})

    return annotate


def _joined(relation, condition, column):
    def annotate(qs, alias):
        rel_alias = f"pz_rel_{alias.lstrip('_')}"
        return qs.alias(**{rel_alias: FilteredRelation(relation, condition=condition)}).annotate(
            **{alias: F(f"{rel_alias}__{column}")}
        )

    return annotate


def _time_to_complete_hours(_now, _viewer_id):
    seconds = Extract(F("completed_at") - F("created_at"), "epoch")
    hours = ExpressionWrapper(seconds / Value(Decimal("3600")), output_field=_DEC)
    return Case(
        When(completed_at__isnull=False, then=Cast(hours, output_field=_DEC)),
        default=Value(None, output_field=_DEC),
        output_field=_DEC,
    )


def _open_item():
    return Q(completed_at__isnull=True) & (Q(state__isnull=True) | ~Q(state__group__in=status_sets.FINISHED))


def _indicator(condition):
    return Case(When(condition, then=Value(Decimal("1"))), default=Value(Decimal("0")), output_field=_DEC)


def _completed_items(_now, _viewer_id):
    # A cancellation ends work but does not count as delivery. A reopened task no longer counts either.
    return _indicator(Q(state__group="completed"))


def _overdue_items(now, _viewer_id):
    today = now.astimezone(buckets.settings_clock()[0]).date()
    return _indicator(_open_item() & Q(target_date__lt=today))


def _age_days(now, _viewer_id):
    open_item = _open_item()
    seconds = Extract(Value(now, output_field=DateTimeField()) - F("created_at"), "epoch")
    days = ExpressionWrapper(seconds / Value(Decimal("86400")), output_field=_DEC)
    return Case(
        When(open_item, then=Cast(days, output_field=_DEC)),
        default=Value(None, output_field=_DEC),
        output_field=_DEC,
    )


GROUPS = {
    "state_id": GroupDef(_direct("state_id"), "uuid"),
    "state__group": GroupDef(lambda rows, alias: rows.annotate(**{alias: status_sets.group_column()}), "str"),
    "priority": GroupDef(_direct("priority"), "str"),
    "project_id": GroupDef(_direct("project_id"), "uuid"),
    "assignees__id": GroupDef(
        _joined("issue_assignee", Q(issue_assignee__deleted_at__isnull=True), "assignee_id"),
        "uuid",
    ),
    "labels__id": GroupDef(
        _joined("label_issue", Q(label_issue__deleted_at__isnull=True), "label_id"),
        "uuid",
    ),
    "created_by": GroupDef(_direct("created_by_id"), "uuid"),
    "cycle_id": GroupDef(
        _joined("issue_cycle", Q(issue_cycle__deleted_at__isnull=True), "cycle_id"),
        "uuid",
    ),
    "issue_module__module_id": GroupDef(
        _joined("issue_module", Q(issue_module__deleted_at__isnull=True), "module_id"),
        "uuid",
    ),
    "type_id": GroupDef(_direct("type_id"), "uuid"),
    "client": GroupDef(_direct("project__pz_clients__client_id"), "uuid"),
}

DATES = {
    "created_at": DateDef(lambda: F("created_at"), instants=True),
    "completed_at": DateDef(lambda: F("completed_at"), instants=True),
    "start_date": DateDef(lambda: F("start_date"), instants=False),
    "target_date": DateDef(lambda: F("target_date"), instants=False),
}


def _logged_entries():
    # Correlated with one scoped work item, so joining labels cannot multiply its time.
    return TimeEntry.finished().filter(issue_id=OuterRef("pk")).order_by().values("issue_id")


def _logged_hours(_now, _viewer_id):
    minutes = Subquery(_logged_entries().annotate(amount=Sum("minutes")).values("amount"))
    return Cast(Cast(Coalesce(minutes, 0), _DEC) / Value(Decimal("60")), _DEC)


def _entry_count(_now, _viewer_id):
    count = Subquery(_logged_entries().annotate(amount=Count("pk")).values("amount"))
    return Cast(Coalesce(count, 0), _DEC)


def _estimated_hours(_now, _viewer_id):
    return Cast(F("pz_effort__minutes"), _DEC) / Value(Decimal("60"))


def _estimate_points(_now, _viewer_id):
    # An estimate in shirt sizes has no number.
    points = When(estimate_point__value__regex=NUMBER, then=Cast("estimate_point__value", _DEC))
    return Case(points, default=Value(None, output_field=_DEC), output_field=_DEC)


MEASURES = {
    "estimate_points": MeasureDef(_estimate_points, label_key="dashboards.measure.estimate_points"),
    "estimated_hours": MeasureDef(_estimated_hours, unit="hours", label_key="dashboards.measure.estimated_hours"),
    "completed_items": MeasureDef(_completed_items, label_key="dashboards.measure.completed_items"),
    "overdue_items": MeasureDef(_overdue_items, label_key="dashboards.measure.overdue_items"),
    "logged_hours": MeasureDef(_logged_hours, unit="hours", label_key="dashboards.measure.logged_hours"),
    "time_entries": MeasureDef(_entry_count, label_key="dashboards.measure.time_entries"),
    "time_to_complete_hours": MeasureDef(
        _time_to_complete_hours, unit="hours", label_key="dashboards.measure.time_to_complete_hours"
    ),
    "age_days": MeasureDef(_age_days, unit="days", label_key="dashboards.measure.age_days"),
}


def labels(key, raw_keys, _viewer_id, locale):
    """Resolve `{raw_key: (label, color)}` for non-null built-in group keys returned from the scoped query."""
    ids = [each for each in raw_keys if each is not None]
    if not ids:
        return {}
    if key == "state_id":
        ar = second_names.read("state", ids)
        rows = State.all_state_objects.filter(id__in=ids).values_list("id", "name", "color")
        return {sid: (i18n.state_name(name, ar.get(sid, ""), locale), color or None) for sid, name, color in rows}
    if key == "state__group":
        catalogue = i18n.catalogue(locale, "dashboards")
        return {val: (catalogue.get(f"state_group.{val}", str(val)), STATE_COLORS.get(val)) for val in ids}
    if key == "priority":
        catalogue = i18n.catalogue(locale, "dashboards")
        return {val: (catalogue.get(f"priority.{val}", str(val)), PRIORITY_COLORS.get(val)) for val in ids}
    if key == "project_id":
        rows = Project.objects.filter(id__in=ids).values_list("id", "name")
        return {pid: (name, None) for pid, name in rows}
    if key == "client":
        # Whoever may open the project may read whom it is done for.
        return {cid: (name, None) for cid, name in Client.objects.filter(id__in=ids).values_list("id", "name")}
    if key in ("assignees__id", "created_by"):
        return {id: (name, None) for id, name in automation_account.names_of(ids, locale).items()}
    if key == "labels__id":
        ar = second_names.read("label", ids)
        rows = Label.objects.filter(id__in=ids).values_list("id", "name", "color")
        return {lid: (i18n.label(name, ar.get(lid, ""), locale), color or None) for lid, name, color in rows}
    if key == "cycle_id":
        rows = Cycle.objects.filter(id__in=ids).values_list("id", "name")
        return {cid: (name, None) for cid, name in rows}
    if key == "issue_module__module_id":
        rows = Module.objects.filter(id__in=ids).values_list("id", "name")
        return {mid: (name, None) for mid, name in rows}
    if key == "type_id":
        ours = {
            row.issue_type_id: i18n.label(row.name_en, row.name_ar, locale)
            for row in ItemType.objects.filter(issue_type_id__in=ids)
        }
        fallback = dict(IssueType.objects.filter(id__in=ids).values_list("id", "name"))
        return {tid: (ours.get(tid) or fallback.get(tid, str(tid)), None) for tid in ids}
    return {val: (str(val), None) for val in ids}


def scope_notice(trees, viewer_id):
    """False only when the filter trees together pin the card to projects (via top-level `and` on `project_id` or
    `project_id__in`) in all of which the viewer holds `project.read`. Never inspects data (conflict 3)."""
    pinned = None
    for each in trees:
        ids = _pinned_in_tree(each)
        if ids is not None:
            pinned = ids if pinned is None else (pinned & ids)
    if not pinned:
        return True
    readable = {place[PROJECT] for place in access.places_with(viewer_id, PROJECT_READ)}
    return not (pinned <= readable)


def _pinned_in_tree(node):
    if not isinstance(node, dict) or not node:
        return None
    op = tree.operator(node)
    if op is not None:
        if op.lower() != "and":
            return None
        children = node[op]
        if not isinstance(children, list):
            return None
        found = None
        for child in children:
            child_ids = _pinned_in_tree(child)
            if child_ids is not None:
                found = child_ids if found is None else (found & child_ids)
        return found
    found = None
    for key in ("project_id", "project_id__in"):
        if key not in node:
            continue
        parsed = _parse_uuids(node[key], many=(key == "project_id__in"))
        if parsed is None:
            return None
        found = parsed if found is None else (found & parsed)
    return found


def _parse_uuids(raw, *, many):
    if many:
        parts = raw if isinstance(raw, list) else str(raw).split(",") if isinstance(raw, str) else None
        if not parts:
            return None
        items = [part.strip() for part in parts if str(part).strip()]
        if not items:
            return None
    else:
        if not isinstance(raw, str | UUID):
            return None
        items = [str(raw).strip()]
    try:
        return {UUID(str(item)) for item in items}
    except (TypeError, ValueError):
        return None


def format_rows(qs, _viewer_id):
    """Drill-down row shape for work items."""
    items = list(qs.select_related("project").prefetch_related("issue_assignee"))
    return [
        {
            "id": item.id,
            "name": item.name,
            "sequence_id": item.sequence_id,
            "project_id": item.project_id,
            "project_identifier": item.project.identifier,
            "state_id": item.state_id,
            "priority": item.priority,
            "assignee_ids": [row.assignee_id for row in item.issue_assignee.all() if row.deleted_at is None],
            "target_date": item.target_date,
        }
        for item in items
    ]


sources.register(
    "work_items",
    groups=GROUPS,
    dates=DATES,
    measures=MEASURES,
    labels=labels,
    apply_filter=query.apply,
    scope_notice=scope_notice,
    outer_ref="pk",
    custom_fields=True,
    count_label_key="dashboards.count.work_items",
    format_rows=format_rows,
    order_by=("-created_at", "pk"),
)
