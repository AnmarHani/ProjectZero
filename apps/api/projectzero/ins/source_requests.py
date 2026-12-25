# SPDX-License-Identifier: AGPL-3.0-only

"""Requests source for the dashboard card compiler."""

from decimal import Decimal
from functools import cached_property
from types import SimpleNamespace
from uuid import UUID

from django.db.models import (
    CharField,
    Count,
    OuterRef,
    Subquery,
    Sum,
    Case,
    DecimalField,
    ExpressionWrapper,
    F,
    FilteredRelation,
    IntegerField,
    Q,
    Value,
    When,
)
from django.db.models.functions import Cast, Coalesce, Extract
from rest_framework.exceptions import ValidationError

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.permissions import DEPARTMENT, DEPT_REQUESTS_READ_ALL
from projectzero.ins import sources
from projectzero.ins.source_filters import DATE_LOOKUPS, UUID_LOOKUPS, date_condition, uuid_condition
from projectzero.ins.source_work_items import PRIORITY_COLORS
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items import values
from projectzero.items.query import conditions, tree
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org import access, automation_account, teams
from projectzero.org.models import Department
from projectzero.req import rows as req_rows
from projectzero.req import scope as req_scope
from projectzero.req.content import issue as req_issue
from projectzero.req.models import Decision, RequestType, Status, Step
from plane.utils.filters import IssueFilterSet

_DEC = DecimalField(max_digits=24, decimal_places=6)
_LIST = SimpleNamespace(filterset_class=IssueFilterSet)
_STATUSES = frozenset(Status.Standard.values)
_DATE_KEYS = ("submitted_at", "opened_at", "resolved_at", "closed_at")
_UUID_COLUMNS = {"department": "department_id", "type": "type_id", "requester": "requester_id"}
_STATUS_LOOKUPS = ("", "__exact", "__in")
STATUS_COLORS = {
    "draft": "#60646C",
    "waiting_for_approval": "#A16207",
    "changes_requested": "#C2410C",
    "open": "#4F46E5",
    "in_progress": "#7C74F0",
    "waiting_for_requester": "#EA7A2F",
    "resolved": "#15803D",
    "closed": "#7D858F",
    "rejected": "#BE123C",
    "cancelled": "#9AA4BC",
}
DECIDED_STEPS = (Step.State.COMPLETE, Step.State.REJECTED, Step.State.SENT_BACK)
_OUTCOMES = {
    Step.State.COMPLETE: "approved",
    Step.State.REJECTED: "rejected",
    Step.State.SENT_BACK: "sent_back",
    Step.State.ACTIVE: "pending",
    Step.State.CANCELLED: "cancelled",
}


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


def _hours_between(start_col, end_col):
    def build(_now, _viewer_id):
        seconds = Extract(F(end_col) - F(start_col), "epoch")
        hours = ExpressionWrapper(seconds / Value(Decimal("3600")), output_field=_DEC)
        return Case(
            When(**{f"{start_col}__isnull": False, f"{end_col}__isnull": False}, then=Cast(hours, output_field=_DEC)),
            default=Value(None, output_field=_DEC),
            output_field=_DEC,
        )

    return build


def _custom_group(qs, field_id, field_type, name):
    joined = f"pz_value_{name.rpartition('_')[2].replace('-', '')}"
    column = F(f"{joined}__{values.COLUMNS[field_type]}")
    if field_type == "checkbox":
        column = Coalesce(column, False)
    elif field_type == "rating":
        column = Cast(column, IntegerField())
    qs = qs.alias(**{joined: FilteredRelation("issue__pz_value", condition=Q(issue__pz_value__field=field_id))})
    return qs.annotate(**{name: column})


def _current_steps(viewer_id):
    return Step.objects.visible_to(viewer_id).filter(
        request_id=OuterRef("pk"), cycle=OuterRef("cycle"), activated_at__isnull=False
    )


def _approval_outcome(qs, alias, viewer_id, _locale):
    outcome = Case(
        *(When(state=state, then=Value(label)) for state, label in _OUTCOMES.items()), output_field=CharField()
    )
    latest = _current_steps(viewer_id).order_by("-number").annotate(_outcome=outcome)
    return qs.annotate(**{alias: Subquery(latest.values("_outcome")[:1])})


def _assigned_team(qs, alias, viewer_id, _locale):
    visible = teams.which(viewer_id, teams.SEE).values("pk")
    team = Case(When(issue__pz_team_work__team_id__in=visible, then=F("issue__pz_team_work__team_id")))
    return qs.annotate(**{alias: team})


GROUPS = {
    "department": GroupDef(_direct("department_id"), "uuid"),
    "type": GroupDef(_direct("type_id"), "uuid"),
    "status": GroupDef(_direct("status__standard"), "str"),
    "requester": GroupDef(_direct("requester_id"), "uuid"),
    "priority": GroupDef(_direct("issue__priority"), "str"),
    "approval_outcome": GroupDef(_approval_outcome, "str", viewer_aware=True),
    "team": GroupDef(_assigned_team, viewer_aware=True),
    "assignees__id": GroupDef(
        _joined("issue__issue_assignee", Q(issue__issue_assignee__deleted_at__isnull=True), "assignee_id"),
        "uuid",
    ),
}

DATES = {key: DateDef(lambda col=key: F(col), instants=True) for key in _DATE_KEYS}


def _approval_duration(*, active):
    def build(now, viewer_id):
        steps = Step.objects.visible_to(viewer_id).filter(request_id=OuterRef("pk"), activated_at__isnull=False)
        if active:
            steps = steps.filter(state=Step.State.ACTIVE, completed_at__isnull=True)
            end = Value(now)
        else:
            steps = steps.filter(state=Step.State.COMPLETE, completed_at__isnull=False)
            end = F("completed_at")
        duration = Extract(end - F("activated_at"), "epoch")
        seconds = steps.order_by().values("request_id").annotate(amount=Sum(duration)).values("amount")
        return Cast(Cast(Subquery(seconds), _DEC) / Value(Decimal("3600")), _DEC)

    return build


def _approval_hours(_now, viewer_id):
    steps = _current_steps(viewer_id)
    first = Subquery(steps.order_by("number").values("activated_at")[:1])
    decision = Decision.objects.visible_to(viewer_id).filter(step_id=OuterRef("pk")).order_by("-decided_at")
    # The latest activated step must end in a decision. A pending or cancelled chain has no final duration.
    final = Subquery(
        steps.order_by("-number")
        .annotate(_finished=Case(When(state__in=DECIDED_STEPS, then=Subquery(decision.values("decided_at")[:1]))))
        .values("_finished")[:1]
    )
    return Cast(Extract(final - first, "epoch") / Value(Decimal("3600")), _DEC)


def late_approval_steps(now):
    return Q(state=Step.State.ACTIVE, completed_at__isnull=True, escalate_at__lte=now) | Q(
        state__in=DECIDED_STEPS, completed_at__gte=F("escalate_at")
    )


def _late_steps(now, viewer_id):
    late = _current_steps(viewer_id).filter(late_approval_steps(now)).order_by().values("request_id")
    return Coalesce(Subquery(late.annotate(_count=Count("pk")).values("_count")), 0)


MEASURES = {
    "approval_hours": MeasureDef(_approval_hours, unit="hours", label_key="dashboards.measure.approval_hours"),
    "step_late": MeasureDef(_late_steps, label_key="dashboards.measure.step_late"),
    "approval_wait_hours": MeasureDef(
        _approval_duration(active=True), unit="hours", label_key="dashboards.measure.approval_wait_hours"
    ),
    "approved_hours": MeasureDef(
        _approval_duration(active=False), unit="hours", label_key="dashboards.measure.approved_hours"
    ),
    "time_to_resolve_hours": MeasureDef(
        _hours_between("opened_at", "resolved_at"),
        unit="hours",
        label_key="dashboards.measure.time_to_resolve_hours",
    ),
    "time_to_open_hours": MeasureDef(
        _hours_between("submitted_at", "opened_at"),
        unit="hours",
        label_key="dashboards.measure.time_to_open_hours",
    ),
}


def labels(key, raw_keys, viewer_id, locale):
    """Resolve `{raw_key: (label, color)}` for non-null built-in group keys returned from the scoped query."""
    ids = [each for each in raw_keys if each is not None]
    if not ids:
        return {}
    if key == "department":
        rows = Department.objects.filter(id__in=ids).values_list("id", "name_en", "name_ar")
        return {did: (i18n.label(en, ar, locale), None) for did, en, ar in rows}
    if key == "type":
        rows = RequestType.objects.filter(id__in=ids).values_list("id", "item_type__name_en", "item_type__name_ar")
        return {tid: (i18n.label(en, ar, locale), None) for tid, en, ar in rows}
    if key == "status":
        catalogue = i18n.catalogue(locale, "queues")
        return {val: (catalogue.get(f"status.{val}", str(val)), STATUS_COLORS.get(val)) for val in ids}
    if key == "approval_outcome":
        return {val: (i18n.t(f"dashboards.approval_outcome.{val}", locale), None) for val in ids}
    if key == "team":
        rows = teams.which(viewer_id, teams.SEE).filter(pk__in=ids).values_list("id", "name_en", "name_ar")
        return {tid: (i18n.label(en, ar, locale), None) for tid, en, ar in rows}
    if key in ("requester", "assignees__id"):
        return {id: (name, None) for id, name in automation_account.names_of(ids, locale).items()}
    if key == "priority":
        catalogue = i18n.catalogue(locale, "dashboards")
        return {val: (catalogue.get(f"priority.{val}", str(val)), PRIORITY_COLORS.get(val)) for val in ids}
    return {val: (str(val), None) for val in ids}


def format_rows(requests, viewer_id):
    """Request access alone does not grant directory access to the assigned team."""
    rows = req_rows.rows(requests, viewer_id)
    ids = {row["pz"]["team"]["id"] for row in rows if row["pz"].get("team")}
    if ids:
        visible = set(teams.which(viewer_id, teams.SEE).filter(pk__in=ids).values_list("pk", flat=True))
        for row in rows:
            if (team := row["pz"].get("team")) and team["id"] not in visible:
                row["pz"]["team"] = None
    return rows


class _RequestFilterBackend(PzFilterBackend):
    """`PzFilterBackend` with request-only keys and published-question custom field visibility."""

    def __init__(self, requests_qs, user_id):
        super().__init__(user_id=user_id)
        self._requests = requests_qs.order_by()

    @cached_property
    def _fields(self):
        return req_scope.visible_fields(self.user_id)

    def _read(self, key, value, plane):
        cond = _request_condition(key, value, self.user_id)
        if cond is not None:
            # Semi-join back through the scoped request queryset so `and`, `or`, and `not` evaluate in one tree.
            return Q(pk__in=self._requests.filter(cond).values("pk"))
        return super()._read(key, value, plane)


def apply_filter(requests_qs, filter_tree, viewer_id):
    """Filter `requests_qs` using the work-item filter engine plus request-specific keys."""
    if not filter_tree:
        return requests_qs, []
    backend = _RequestFilterBackend(requests_qs, viewer_id)
    issues_qs = req_issue.of(requests_qs)
    try:
        matched = backend.filter_queryset(None, issues_qs, _LIST, filter_data=filter_tree)
    except ValidationError as error:
        details = {"path": str(error.detail.get("path", "")), "code": str(error.detail["code"])}
        raise Invalid("invalid_filter", details) from None
    return requests_qs.filter(pk__in=matched.values("pk")), backend.ignored


def _request_condition(key, value, user_id):
    for base, column in _UUID_COLUMNS.items():
        if key.startswith(base) and key.removeprefix(base) in UUID_LOOKUPS:
            return uuid_condition(column, key.removeprefix(base), value, user_id, tokens=(base == "requester"))
    if key.startswith("status") and key.removeprefix("status") in _STATUS_LOOKUPS:
        return _status_condition(key.removeprefix("status"), value)
    for base in _DATE_KEYS:
        if key.startswith(base) and key.removeprefix(base) in DATE_LOOKUPS:
            return date_condition(base, key.removeprefix(base), value, instants=True)
    return None


def _status_condition(suffix, raw):
    values_list = conditions.listed(raw) if suffix == "__in" else [raw]
    cleaned = [str(part).strip() for part in values_list if part is not None and str(part).strip()]
    if not cleaned or any(part not in _STATUSES for part in cleaned):
        raise conditions.Bad(conditions.VALUE)
    if suffix == "__in":
        return Q(status__standard__in=cleaned)
    return Q(status__standard=cleaned[0])


def scope_notice(trees, viewer_id):
    """False only when the filter trees together pin the card to departments in all of which the viewer holds
    `dept.requests.read_all`. Resolvers see only some types, so their card always carries the notice."""
    pinned = None
    for each in trees:
        ids = _pinned_in_tree(each)
        if ids is not None:
            pinned = ids if pinned is None else (pinned & ids)
    if not pinned:
        return True
    readable = {
        dept_id
        for (kind, dept_id), there in access.held(viewer_id).items()
        if kind == DEPARTMENT and DEPT_REQUESTS_READ_ALL in there.flowing
    }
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
    for key in ("department", "department__exact", "department__in"):
        if key not in node:
            continue
        parsed = _parse_uuids(node[key], many=(key == "department__in"))
        if parsed is None:
            return None
        found = parsed if found is None else (found & parsed)
    return found


def _parse_uuids(raw, *, many):
    if many:
        parts = raw if isinstance(raw, list) else str(raw).split(",") if isinstance(raw, str) else None
        if not parts:
            return None
        items = [str(part).strip() for part in parts if str(part).strip()]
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


sources.register(
    "requests",
    groups=GROUPS,
    dates=DATES,
    measures=MEASURES,
    labels=labels,
    apply_filter=apply_filter,
    scope_notice=scope_notice,
    outer_ref="pk",
    custom_fields=True,
    custom_group=_custom_group,
    count_label_key="dashboards.count.requests",
    visible_fields=req_scope.visible_fields,
    format_rows=format_rows,
    order_by=("-submitted_at", "-created_at", "pk"),
)
