# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from uuid import UUID

from django.db import transaction
from django.db.models import OuterRef, Q, Subquery
from django.db.models.functions import Coalesce, Greatest
from rest_framework.response import Response

from projectzero.auto import kinds, registry, rules
from projectzero.auto.flow import classic
from projectzero.auto.flow.graph import Graph
from projectzero.auto.flow_models import FlowRun
from projectzero.auto.models import Rule, Run
from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.permissions import PROJECT, PROJECT_AUTOMATION_MANAGE
from projectzero.core.views import PzAPIView, page_size
from projectzero.org import access
from projectzero.org.models import Department
from plane.db.models import Issue

PAGE = 50


def _scope(request):
    """The place in the address, such as `?project=…`. How long the list shall be says nothing about it."""
    given = request.query_params.copy()
    given.pop("per_page", None)
    if not given:
        return None
    if any(len(values) != 1 for _, values in given.lists()):
        raise rules.Bad("invalid_place", "place")
    place = rules.place_of(given)
    rules.guard(request.user.id, place)
    return place


def _list(rows, user):
    latest = Run.objects.filter(rule=OuterRef("pk")).order_by("-started_at", "-id")
    of_flow = FlowRun.objects.filter(rule=OuterRef("pk"), input__isnull=False).exclude(source="test")
    of_flow = of_flow.order_by("-started_at", "-id")
    # A classic rule that was published as a flow keeps the runs of its first life.
    rows = (
        rows.select_related("author", "live")
        .annotate(
            last_at=Coalesce(Subquery(of_flow.values("started_at")[:1]), Subquery(latest.values("started_at")[:1])),
            last_outcome=Coalesce(Subquery(of_flow.values("status")[:1]), Subquery(latest.values("outcome")[:1])),
        )
        .order_by(Greatest("updated_at", "drafted_at").desc(), "-id")
    )
    cache = {}
    return [_show(row) for row in rows if rules.visible(user.id, row, cache)]


def _show(rule):
    return {
        "id": rule.id,
        "name": rule.name,
        "place": rule.place,
        "state": rule.state,
        "stopped_because": rule.stopped_because,
        "author": {"id": rule.author_id, "display_name": rule.author.display_name},
        "trigger": rule.trigger,
        "conditions": rule.conditions,
        "actions": rule.actions,
        "consecutive_failures": rule.consecutive_failures,
        "last_run": {"at": rule.last_at, "outcome": rule.last_outcome} if rule.last_at else None,
        "can_edit": True,
        "updated_at": rule.updated_at,
        "description": rule.description,
        "flow": not rule.is_classic,
        "steps": classic.kinds_of(rule) if rule.graph is None else Graph(rule.graph).kinds(),
        "problems": rule.problems,
    }


@transaction.atomic
def _save(request, rule_id=None):
    row = rules.save(request.user, request.data, rule_id)
    [answer] = _list(Rule.objects.filter(id=row.id), request.user)
    return Response(answer, status=200 if rule_id else 201)


class _Management(PzAPIView):
    access_rule = "custom"

    def handle_exception(self, exc):
        if isinstance(exc, registry.Bad):
            key = "automation.error.bad_value"
            for feature, kind in (("flows", "problem"), ("automation", "error")):
                if f"{kind}.{exc.code}" in i18n.catalogue("en", feature):
                    key = f"{feature}.{kind}.{exc.code}"
            exc = Invalid("invalid_rule", {"code": exc.code, "path": exc.path}, message_key=key)
        return super().handle_exception(exc)


class OptionsView(_Management):
    def get(self, request):
        place = _scope(request)
        locale = i18n.locale_of(request.user)
        if not place:
            projects = kinds.projects(request.user.id, PROJECT_AUTOMATION_MANAGE)
            departments = Department.objects.filter(pk__in=rules.departments(request.user.id)).order_by("name_en", "pk")
            return Response(
                {
                    "projects": list(projects.values("id", "name")),
                    "departments": [
                        {"id": d.pk, "name": i18n.label(d.name_en, d.name_ar, locale)} for d in departments
                    ],
                }
            )
        options = registry.options(place, locale)
        if PROJECT in place:
            options.update(kinds.options(place, request.user.id, locale))
        else:
            options.update(registry.requests.options(place, request.user.id, locale))
        return Response(options)


class RulesView(_Management):
    def get(self, request):
        place = _scope(request)
        rows = (
            rules.at(place)
            if place
            else Rule.objects.filter(
                Q(project__in=kinds.projects(request.user.id, PROJECT_AUTOMATION_MANAGE))
                | Q(department_id__in=rules.departments(request.user.id))
                | (Q(project=None, department=None) if rules.manages_all(request.user.id) else Q(pk__in=[]))
            )
        )
        return Response({"results": _list(rows, request.user)})

    def post(self, request):
        return _save(request)


class RuleView(_Management):
    def patch(self, request, rule_id):
        return _save(request, rule_id)

    def delete(self, request, rule_id):
        rules.delete(request.user, rule_id)
        return Response(status=204)


def _page(rule, cursor, size):
    runs = rule.runs.order_by("-started_at", "-id")
    if cursor:
        try:
            previous = runs.get(pk=UUID(cursor))
        except (ValueError, Run.DoesNotExist):
            raise Invalid("invalid_cursor", message_key="automation.invalid_cursor") from None
        runs = runs.filter(
            Q(started_at__lt=previous.started_at) | Q(started_at=previous.started_at, id__lt=previous.id)
        )
    return list(runs[: size + 1])


def _error(code, locale):
    if not code:
        return None
    texts = i18n.catalogue(locale, "automation")
    if "error." + code not in texts:
        code = "run_failed"
    return {"code": code, "message": texts["error." + code]}


class RunsView(_Management):
    def get(self, request, rule_id):
        rule = rules.one(request.user.id, rule_id)
        size = page_size(request, PAGE)
        runs = _page(rule, request.query_params.get("cursor"), size)
        locale = i18n.locale_of(request.user)
        ids = [r.issue_id for r in runs[:size]]
        if rule.department_id:
            links = registry.requests.links(rule, request.user.id, ids)
        else:
            visible = access.visible_issue_ids(request.user.id, ids)
            items = Issue.objects.filter(id__in=visible, project_id=rule.project_id).select_related("project")
            links = {item.id: {"id": item.id, "ref": f"{item.project.identifier}-{item.sequence_id}"} for item in items}
        return Response(
            {
                "results": [
                    {
                        "id": r.id,
                        "rule_id": rule.id,
                        "started_at": r.started_at,
                        "depth": r.depth,
                        "outcome": r.outcome,
                        "error": _error(r.error, locale),
                        "item": links.get(r.issue_id),
                    }
                    for r in runs[:size]
                ],
                "next_cursor": runs[size - 1].id if len(runs) > size else None,
            }
        )
