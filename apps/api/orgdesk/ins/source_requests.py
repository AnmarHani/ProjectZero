# SPDX-License-Identifier: AGPL-3.0-only

"""Requests source for the dashboard card compiler (FR-20.7, FR-20.10, FR-04.13)."""

from decimal import Decimal
from functools import cached_property
from types import SimpleNamespace
from uuid import UUID

from django.db.models import Case, DecimalField, ExpressionWrapper, F, FilteredRelation, IntegerField, Q, Value, When
from django.db.models.functions import Cast, Coalesce, Extract
from rest_framework.exceptions import ValidationError

from orgdesk.core import i18n
from orgdesk.core.errors import Invalid
from orgdesk.core.permissions import DEPARTMENT, DEPT_REQUESTS_READ_ALL
from orgdesk.ins import sources
from orgdesk.ins.sources import DateDef, GroupDef, MeasureDef
from orgdesk.items import fields, values
from orgdesk.items.query import conditions, dynamic, tree
from orgdesk.items.query.backend import OdFilterBackend
from orgdesk.org import access
from orgdesk.org.models import Department
from orgdesk.req import rows as req_rows
from orgdesk.req import scope as req_scope
from orgdesk.req.content import issue as req_issue
from orgdesk.req.models import RequestType, Status
from plane.db.models import User
from plane.utils.filters import IssueFilterSet

_DEC = DecimalField(max_digits=24, decimal_places=6)
_LIST = SimpleNamespace(filterset_class=IssueFilterSet)
_STATUSES = frozenset(Status.Standard.values)
_DATE_KEYS = ("submitted_at", "opened_at", "resolved_at", "closed_at")
_DATE_LOOKUPS = ("", "__exact", "__gte", "__lte", "__range", "__relative", "__isnull")
_UUID_COLUMNS = {"department": "department_id", "type": "type_id", "requester": "requester_id"}
_UUID_LOOKUPS = ("", "__exact", "__in", "__isnull")
_STATUS_LOOKUPS = ("", "__exact", "__in")


def _direct(field_name):
    def annotate(qs, alias):
        return qs.annotate(**{alias: F(field_name)})

    return annotate


def _joined(relation, condition, column):
    def annotate(qs, alias):
        rel_alias = f"od_rel_{alias.lstrip('_')}"
        return qs.alias(**{rel_alias: FilteredRelation(relation, condition=condition)}).annotate(
            **{alias: F(f"{rel_alias}__{column}")}
        )

    return annotate


def _hours_between(start_col, end_col):
    def build(_now):
        seconds = Extract(F(end_col) - F(start_col), "epoch")
        hours = ExpressionWrapper(seconds / Value(Decimal("3600")), output_field=_DEC)
        return Case(
            When(**{f"{start_col}__isnull": False, f"{end_col}__isnull": False}, then=Cast(hours, output_field=_DEC)),
            default=Value(None, output_field=_DEC),
            output_field=_DEC,
        )

    return build


def _custom_group(qs, field_id, field_type, name):
    joined = f"od_value_{name.rpartition('_')[2].replace('-', '')}"
    column = F(f"{joined}__{values.COLUMNS[field_type]}")
    if field_type == "checkbox":
        column = Coalesce(column, False)
    elif field_type == "rating":
        column = Cast(column, IntegerField())
    qs = qs.alias(**{joined: FilteredRelation("issue__od_value", condition=Q(issue__od_value__field=field_id))})
    return qs.annotate(**{name: column})


GROUPS = {
    "department": GroupDef(_direct("department_id"), "uuid"),
    "type": GroupDef(_direct("type_id"), "uuid"),
    "status": GroupDef(_direct("status__standard"), "str"),
    "requester": GroupDef(_direct("requester_id"), "uuid"),
    "priority": GroupDef(_direct("issue__priority"), "str"),
    "assignees__id": GroupDef(
        _joined("issue__issue_assignee", Q(issue__issue_assignee__deleted_at__isnull=True), "assignee_id"),
        "uuid",
    ),
}

DATES = {key: DateDef(lambda col=key: F(col), instants=True) for key in _DATE_KEYS}

MEASURES = {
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


def labels(key, raw_keys, _viewer_id, locale):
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
        return {val: (catalogue.get(f"status.{val}", str(val)), None) for val in ids}
    if key in ("requester", "assignees__id"):
        rows = User.objects.filter(id__in=ids).values_list("id", "display_name")
        return {uid: (name, None) for uid, name in rows}
    if key == "priority":
        catalogue = i18n.catalogue(locale, "dashboards")
        return {val: (catalogue.get(f"priority.{val}", str(val)), None) for val in ids}
    return {val: (str(val), None) for val in ids}


class _RequestFilterBackend(OdFilterBackend):
    """`OdFilterBackend` with request-only keys and published-question custom field visibility."""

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
        if key.startswith(base) and key.removeprefix(base) in _UUID_LOOKUPS:
            return _uuid_condition(column, key.removeprefix(base), value, user_id, tokens=(base == "requester"))
    if key.startswith("status") and key.removeprefix("status") in _STATUS_LOOKUPS:
        return _status_condition(key.removeprefix("status"), value)
    for base in _DATE_KEYS:
        if key.startswith(base) and key.removeprefix(base) in _DATE_LOOKUPS:
            return _date_condition(base, key.removeprefix(base), value)
    return None


def _uuid_condition(column, suffix, raw, user_id, *, tokens=False):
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


def _status_condition(suffix, raw):
    values_list = conditions.listed(raw) if suffix == "__in" else [raw]
    cleaned = [str(part).strip() for part in values_list if part is not None and str(part).strip()]
    if not cleaned or any(part not in _STATUSES for part in cleaned):
        raise conditions.Bad(conditions.VALUE)
    if suffix == "__in":
        return Q(status__standard__in=cleaned)
    return Q(status__standard=cleaned[0])


def _date_condition(column, suffix, raw):
    if suffix == "__isnull":
        return Q(**{f"{column}__isnull": _flag(raw)})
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
    return dynamic.within(column, first, last, instants=True)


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
    format_rows=req_rows.rows,
    order_by=("-submitted_at", "-created_at", "pk"),
)
