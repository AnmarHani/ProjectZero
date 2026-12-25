# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Activated approval steps and their recorded working-time deadlines."""

from decimal import Decimal
from types import SimpleNamespace

from django.contrib.postgres.expressions import ArraySubquery
from django.contrib.postgres.fields import ArrayField
from django.db.models import Case, CharField, DecimalField, F, Func, OuterRef, Q, UUIDField, Value, When
from django.db.models.functions import MD5, Cast, Coalesce, Extract, Now, NullIf
from rest_framework.exceptions import ValidationError

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_MEMBERS_MANAGE,
    DEPT_REQUESTS_READ_ALL,
    DEPT_SETTINGS_MANAGE,
    DEPT_STRUCTURE_MANAGE,
    ORG_DEPARTMENTS_MANAGE,
    ORGANIZATION,
)
from projectzero.ins import source_requests, sources
from projectzero.ins.source_filters import DATE_LOOKUPS, UUID_LOOKUPS, date_condition, uuid_condition
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items.query import conditions
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org import access, people
from projectzero.org.access import scoped
from projectzero.org.models import Department, DepartmentMember
from projectzero.req import queues
from projectzero.req.models import Assignment, Step
from plane.utils.filters import IssueFilterSet

DATES = {"waiting_since": "activated_at", "approval_decided_at": "decision_at", "approval_due_at": "escalate_at"}
TARGET_STATES = ("scheduled", "at_risk", "late", "met", "missed", "unavailable")
DECIDED = source_requests.DECIDED_STEPS
FIELD = DecimalField(max_digits=24, decimal_places=6)
ASKED = (Assignment.State.WAITING, Assignment.State.DECIDED, Assignment.State.SUPERSEDED)


def _steps(viewer_id):
    active = Q(state=Step.State.ACTIVE, completed_at__isnull=True)
    decided = Q(state__in=DECIDED, completed_at__isnull=False)
    target_state = Case(
        When(Q(escalate_at__isnull=True), then=Value("unavailable")),
        When(decided & Q(completed_at__lt=F("escalate_at")), then=Value("met")),
        When(decided, then=Value("missed")),
        When(active & Q(escalate_at__lte=Now()), then=Value("late")),
        When(active & Q(remind_at__lte=Now()), then=Value("at_risk")),
        When(active, then=Value("scheduled")),
        default=Value("unavailable"),
        output_field=CharField(),
    )
    return (
        Step.objects.visible_to(viewer_id)
        .filter(request__submitted_at__isnull=False, activated_at__isnull=False)
        .annotate(approval_target_state=target_state, decision_at=Case(When(decided, then=F("completed_at"))))
    )


def _elapsed(now, _viewer_id):
    end = Case(
        When(state__in=DECIDED, then=F("completed_at")),
        When(state=Step.State.ACTIVE, then=Value(now)),
        default=Value(None),
    )
    return Cast(Extract(end - F("activated_at"), "epoch") / Value(Decimal("3600")), FIELD)


def _late(now, _viewer_id):
    return Case(When(source_requests.late_approval_steps(now), then=Value(1)), default=Value(0))


def _localized_step_name(locale):
    first, second = ("name_ar", "name_en") if locale == "ar" else ("name_en", "name_ar")
    return Coalesce(NullIf(F(first), Value("")), NullIf(F(second), Value("")))


def _step_name(qs, alias, _viewer_id, locale):
    # Keep drill keys short and separate from the missing-value group even for a step named "None".
    return qs.annotate(**{alias: MD5(_localized_step_name(locale))})


def _visible_departments(viewer_id):
    if access.can(viewer_id, ORG_DEPARTMENTS_MANAGE, {ORGANIZATION: True}):
        return Department.objects.all()
    managing = {DEPT_MEMBERS_MANAGE, DEPT_SETTINGS_MANAGE, DEPT_STRUCTURE_MANAGE}
    managed = [
        key
        for (kind, key), held in access.held(viewer_id).items()
        if kind == DEPARTMENT and managing & held.permissions
    ]
    member_of = DepartmentMember.objects.filter(user_id=viewer_id).values("department_id")
    return Department.objects.filter(Q(pk__in=managed) | Q(pk__in=member_of))


def _asked_assignments(viewer_id, type_ids, step_id):
    return (
        Assignment.objects.visible_to(viewer_id)
        .filter(
            step_id=step_id,
            state__in=ASKED,
            request__type_id__in=type_ids,
            approver__is_active=True,
            approver__is_bot=False,
        )
        .order_by()
    )


def _approvers(viewer_id):
    allowed = access.types_with(viewer_id, DEPT_REQUESTS_READ_ALL)
    if not allowed:
        return Value([], output_field=ArrayField(UUIDField()))
    return ArraySubquery(_asked_assignments(viewer_id, allowed, OuterRef("pk")).values("approver_id").distinct())


def _approver_departments(viewer_id):
    allowed = access.types_with(viewer_id, DEPT_REQUESTS_READ_ALL)
    if not allowed:
        return Value([], output_field=ArrayField(UUIDField()))
    approvers = _asked_assignments(viewer_id, allowed, OuterRef(OuterRef("pk"))).values("approver_id")
    members = DepartmentMember.objects.filter(user_id__in=approvers, department_id__in=_visible_departments(viewer_id))
    return ArraySubquery(members.order_by().values("department_id").distinct())


class _UnnestUUID(Func):
    function = "UNNEST"
    output_field = UUIDField()
    set_returning = True


def _people_groups(ids):
    def annotate(qs, alias, viewer_id, _locale):
        return qs.annotate(**{alias: _UnnestUUID(ids(viewer_id))})

    def match(qs, key, viewer_id, _locale):
        if key is None:
            return qs.none()
        return qs.alias(_approval_groups=ids(viewer_id)).filter(_approval_groups__contains=[key])

    return GroupDef(annotate, viewer_aware=True, match=match)


def _category(key, suffix, raw):
    choices = TARGET_STATES if key == "approval_target_state" else Step.State.values
    values = conditions.listed(raw) if suffix == "__in" else [raw]
    values = [str(value).strip() for value in values]
    if not values or any(value not in choices for value in values):
        raise conditions.Bad(conditions.VALUE)
    column = "state" if key == "approval_state" else key
    return Q(**{f"{column}__in": values})


class _ApprovalStepFilters(PzFilterBackend):
    def _read(self, key, value, plane):
        base, separator, lookup = key.partition("__")
        suffix = separator + lookup
        if base == "department" and suffix in UUID_LOOKUPS:
            return uuid_condition("request__department_id", suffix, value, self.user_id)
        if base in DATES and suffix in DATE_LOOKUPS:
            return date_condition(DATES[base], suffix, value, instants=True)
        if base in ("approval_state", "approval_target_state") and suffix in ("", "__exact", "__in"):
            return _category(base, suffix, value)
        if key not in self.ignored:
            self.ignored.append(key)
        return None


def apply_filter(items, tree, viewer_id):
    backend = _ApprovalStepFilters(viewer_id)
    view = SimpleNamespace(filterset_class=IssueFilterSet)
    try:
        filtered = backend.filter_queryset(None, items, view, filter_data=tree)
    except ValidationError as error:
        raise Invalid("invalid_filter", error.detail) from None
    return filtered, backend.ignored


def _labels(key, values, viewer_id, locale):
    if key in ("approval_state", "approval_target_state"):
        return {value: (i18n.t(f"dashboards.{key}.{value}", locale), None) for value in values}
    if key == "approval_step_name":
        names = _steps(viewer_id).annotate(_step_name=_localized_step_name(locale), _step_key=MD5(F("_step_name")))
        rows = names.filter(_step_key__in=values).order_by().values_list("_step_key", "_step_name").distinct()
        return {key: (name, None) for key, name in rows}
    if key == "approver":
        names = people.active().filter(pk__in=values).values_list("id", "display_name")
        return {person_id: (name, None) for person_id, name in names}
    if key == "approver_department":
        rows = _visible_departments(viewer_id).filter(pk__in=values).values_list("id", "name_en", "name_ar")
        return {key: (i18n.label(en, ar, locale), None) for key, en, ar in rows}
    return source_requests.labels(key, values, viewer_id, locale)


def format_rows(items, _viewer_id):
    locale = i18n.current_locale()
    return [
        {
            "id": step.pk,
            "kind": "request",
            "name": step.request.issue.name,
            "project_id": step.request.issue.project_id,
            "assignee_ids": [],
            "pz": {
                "number": queues.number(step.request.issue),
                "department": {
                    "label": i18n.label(step.request.department.name_en, step.request.department.name_ar, locale),
                },
            },
            "approval_step": {
                "name": i18n.label(step.name_en, step.name_ar, locale),
                "number": step.number,
                "state": i18n.t(f"dashboards.approval_state.{step.state}", locale),
                "target_state": i18n.t(f"dashboards.approval_target_state.{step.approval_target_state}", locale),
                "due_at": step.escalate_at,
            },
        }
        for step in items.select_related("request__issue__project", "request__department")
    ]


scoped.register_source("approval_steps", _steps)
sources.register(
    "approval_steps",
    groups={
        "department": GroupDef(source_requests._direct("request__department_id")),
        "approval_state": GroupDef(source_requests._direct("state"), "str"),
        "approval_target_state": GroupDef(source_requests._direct("approval_target_state"), "str"),
        "approval_step_name": GroupDef(_step_name, "str", viewer_aware=True),
        "approver": _people_groups(_approvers),
        "approver_department": _people_groups(_approver_departments),
    },
    dates={key: DateDef(lambda column=column: F(column), instants=True) for key, column in DATES.items()},
    measures={
        "approval_elapsed_hours": MeasureDef(
            _elapsed, unit="hours", label_key="dashboards.measure.approval_elapsed_hours"
        ),
        "late_steps": MeasureDef(_late, label_key="dashboards.measure.late_steps"),
    },
    labels=_labels,
    apply_filter=apply_filter,
    scope_notice=source_requests.scope_notice,
    custom_fields=False,
    format_rows=format_rows,
    order_by=("-activated_at", "pk"),
)
