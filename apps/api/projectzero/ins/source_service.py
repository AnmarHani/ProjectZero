# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Scoped response and resolution clocks, and feedback from resolved requests."""

from types import SimpleNamespace

from django.db.models import Case, CharField, DecimalField, F, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Cast, Extract, Greatest, Now
from rest_framework.exceptions import ValidationError

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.permissions import DEPT_REQUESTS_ASSIGN
from projectzero.ins import source_requests, sources
from projectzero.ins.source_filters import DATE_LOOKUPS, UUID_LOOKUPS, date_condition, uuid_condition
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items.query import conditions
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org import access
from projectzero.org.access import scoped
from projectzero.req import queues, scope
from projectzero.req.models import Status, Target
from projectzero.req.rating_models import Rating
from plane.utils.filters import IssueFilterSet

TARGET_DATES = {"target_start": "started_at", "target_due": "active_due", "target_completed": "completed_at"}
TARGET_CHOICES = {
    "target_kind": ("response", "resolution"),
    "target_state": ("scheduled", "at_risk", "late", "paused", "met", "missed"),
}
NUMBER = DecimalField(max_digits=24, decimal_places=6)


def _targets(viewer_id):
    return Target.objects.visible_to(viewer_id).annotate(
        target_kind=F("kind"),
        active_due=Case(When(paused_at__isnull=True, then=F("due_at"))),
        target_state=Case(
            When(met=True, then=Value("met")),
            When(met=False, then=Value("missed")),
            When(paused_at__isnull=False, then=Value("paused")),
            When(due_at__lt=Now(), then=Value("late")),
            When(warn_at__lte=Now(), then=Value("at_risk")),
            default=Value("scheduled"),
            output_field=CharField(),
        ),
    )


def _feedback(viewer_id):
    # Include requests without a reply so the response rate has a real denominator. A resolver
    # with permission to open the request is not necessarily allowed to read its feedback.
    allowed = access.types_with(viewer_id, DEPT_REQUESTS_ASSIGN)
    score = Rating.objects.visible_to(viewer_id).filter(request_id=OuterRef("pk"))
    return (
        scope.requests(viewer_id, include_emergency=False)
        .filter(
            type_id__in=allowed,
            status__standard__in=(Status.Standard.RESOLVED, Status.Standard.CLOSED),
            resolved_at__isnull=False,
            submitted_at__isnull=False,
        )
        .annotate(service_score=Subquery(score.values("score")[:1]))
    )


def _labels(key, values, viewer_id, locale):
    if key in TARGET_CHOICES:
        return {value: (i18n.t(f"dashboards.{key}.{value}", locale), None) for value in values}
    if key == "rating":
        return {value: (str(value), None) for value in values}
    return source_requests.labels(key, values, viewer_id, locale)


class _ServiceFilters(PzFilterBackend):
    def _read(self, key, value, plane):
        base, sep, lookup = key.partition("__")
        suffix = sep + lookup
        if base == "department" and suffix in UUID_LOOKUPS:
            return uuid_condition(self.department, suffix, value, self.user_id)
        if base in self.dates and suffix in DATE_LOOKUPS:
            return date_condition(self.dates[base], suffix, value, instants=True)
        if self.department == "request__department_id" and base in TARGET_CHOICES and suffix in ("", "__exact", "__in"):
            choices = conditions.listed(value) if suffix == "__in" else [value]
            choices = [str(item).strip() for item in choices]
            if not choices or any(item not in TARGET_CHOICES[base] for item in choices):
                raise conditions.Bad(conditions.VALUE)
            return Q(**{f"{base}__in": choices})
        if key not in self.ignored:
            self.ignored.append(key)
        return None


def _filter(department, dates):
    def apply(rows, tree, viewer_id):
        backend = _ServiceFilters(viewer_id)
        backend.department, backend.dates = department, dates
        view = SimpleNamespace(filterset_class=IssueFilterSet)
        try:
            filtered = backend.filter_queryset(None, rows, view, filter_data=tree)
        except ValidationError as error:
            raise Invalid("invalid_filter", error.detail) from None
        return filtered, backend.ignored

    return apply


def _format_targets(items, _viewer_id):
    locale = i18n.current_locale()
    return [
        {
            "id": target.pk,
            "kind": "request",
            "name": target.request.issue.name,
            "project_id": target.request.issue.project_id,
            "assignee_ids": [],
            "pz": {"number": queues.number(target.request.issue)},
            "target": {
                "kind": i18n.t(f"dashboards.target_kind.{target.kind}", locale),
                "state": i18n.t(f"dashboards.target_state.{target.target_state}", locale),
                "due_at": target.active_due,
            },
        }
        for target in items.select_related("request__issue__project")
    ]


def _ratings(rows, alias):
    # Keep the total denominator while omitting nonrespondents from the score distribution.
    return rows.filter(service_score__isnull=False).annotate(**{alias: F("service_score")})


def _over_target(*_args):
    # Only stopped clocks have a final calendar-adjusted duration.
    elapsed_minutes = Cast(Extract("elapsed", "epoch"), NUMBER) / Value(60)
    difference = (elapsed_minutes - F("minutes")) / Value(60)
    return Case(
        When(met=False, then=Greatest(Cast(difference, NUMBER), Value(0), output_field=NUMBER)),
        When(met=True, then=Value(0)),
        output_field=NUMBER,
    )


def _rated(*_args):
    return Case(When(service_score__isnull=False, then=Value(1)), default=Value(0), output_field=NUMBER)


def _met(*_args):
    return Case(When(met=True, then=Value(1)), When(met=False, then=Value(0)), output_field=NUMBER)


scoped.register_source("service_targets", _targets)
sources.register(
    "service_targets",
    groups={
        "department": GroupDef(source_requests._direct("request__department_id")),
        "target_kind": GroupDef(source_requests._direct("target_kind"), "str"),
        "target_state": GroupDef(source_requests._direct("target_state"), "str"),
    },
    dates={key: DateDef(lambda column=column: F(column), instants=True) for key, column in TARGET_DATES.items()},
    measures={
        "target_minutes": MeasureDef(lambda *_: F("minutes"), label_key="dashboards.measure.target_minutes"),
        "hours_over_target": MeasureDef(_over_target, unit="hours", label_key="dashboards.measure.hours_over_target"),
        "met_targets": MeasureDef(_met, label_key="dashboards.measure.met_targets"),
    },
    labels=_labels,
    apply_filter=_filter("request__department_id", TARGET_DATES),
    custom_fields=False,
    format_rows=_format_targets,
    order_by=("active_due", "pk"),
)
scoped.register_source("request_ratings", _feedback)
sources.register(
    "request_ratings",
    groups={"department": GroupDef(source_requests._direct("department_id")), "rating": GroupDef(_ratings, "int")},
    dates={"resolved_at": DateDef(lambda: F("resolved_at"), instants=True)},
    measures={
        "rating_score": MeasureDef(lambda *_: F("service_score"), label_key="dashboards.measure.rating_score"),
        "rated_requests": MeasureDef(_rated, label_key="dashboards.measure.rated_requests"),
    },
    labels=_labels,
    apply_filter=_filter("department_id", {"resolved_at": "resolved_at"}),
    custom_fields=False,
    format_rows=source_requests.format_rows,
    order_by=("-resolved_at", "pk"),
)
