# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from collections import defaultdict

from django.db.models import Q
from rest_framework.response import Response

from projectzero.auto import rules
from projectzero.auto.flow import approvals, examples, flows, run, scope, steps, texts, webhooks
from projectzero.auto.flow_models import FlowRun, Step
from projectzero.auto.registry import Bad
from projectzero.auto.views import PAGE, _Management, _scope
from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.permissions import ORGANIZATION
from projectzero.core.views import PzAPIView, page_size
from projectzero.org import access
from plane.db.models import Issue


def _body(request):
    if not isinstance(request.data, dict):
        raise Bad("bad_value")
    return request.data


class CatalogueView(_Management):
    def get(self, request):
        place = _scope(request)
        if not place:
            place = {ORGANIZATION: True}
            rules.guard(request.user.id, place)
        return Response(steps.catalogue(request.user.id, place, i18n.locale_of(request.user)))


class ExamplesView(_Management):
    def get(self, request):
        return Response({"results": examples.every(i18n.locale_of(request.user))})


class FlowsView(_Management):
    def post(self, request):
        return Response(flows.create(request.user, _body(request)), status=201)


class FlowView(_Management):
    def get(self, request, flow_id):
        return Response(flows.show(rules.one(request.user.id, flow_id), request.user))

    def patch(self, request, flow_id):
        return Response(flows.save(request.user, flow_id, _body(request)))

    def delete(self, request, flow_id):
        rules.delete(request.user, flow_id)
        return Response(status=204)


class PublishView(_Management):
    def post(self, request, flow_id):
        return Response(flows.publish(request.user, flow_id, _body(request)))


class StateView(_Management):
    def post(self, request, flow_id):
        given = _body(request)
        return Response(flows.set_state(request.user, flow_id, given.get("state"), given))


class VersionsView(_Management):
    def get(self, request, flow_id):
        return Response({"results": flows.versions(rules.one(request.user.id, flow_id))})


class RestoreView(_Management):
    def post(self, request, flow_id, number):
        return Response(flows.restore(request.user, flow_id, number, _body(request)))


class RecentItemsView(_Management):
    def get(self, request, flow_id):
        rule = rules.one(request.user.id, flow_id)
        return Response({"results": flows.recent(request.user, rule, request.query_params.get("trigger"))})


class TestView(_Management):
    # Its name is no order to the test runner.
    __test__ = False

    def post(self, request, flow_id):
        return Response(_row(flows.test(request.user, flow_id, _body(request)), request.user), status=201)


class StartView(_Management):
    def post(self, request, flow_id):
        return Response(_row(flows.start(request.user, flow_id, _body(request)), request.user), status=201)


class FlowRunsView(_Management):
    def get(self, request, flow_id):
        rule, status = rules.one(request.user.id, flow_id), request.query_params.get("status")
        rows = rule.flow_runs.filter(input__isnull=False).order_by("-started_at", "-id")
        if status:
            if status not in FlowRun.Status.values:
                raise Bad("bad_value", "status")
            rows = rows.filter(status=status)
        if cursor := request.query_params.get("cursor"):
            last = rule.flow_runs.filter(id=scope.uuid_of(cursor)).first()
            if not last:
                raise Invalid("invalid_cursor", message_key="automation.invalid_cursor")
            rows = rows.filter(Q(started_at__lt=last.started_at) | Q(started_at=last.started_at, id__lt=last.id))
        size = page_size(request, PAGE)
        found = list(rows.select_related("author", "version").defer("input", "tokens", "loops")[: size + 1])
        links = _links(request.user, found[:size])
        results = [_row(each, request.user, links) for each in found[:size]]
        return Response({"results": results, "next_cursor": found[size - 1].id if len(found) > size else None})


class FlowRunView(_Management):
    def get(self, request, run_id):
        return Response(_whole(flows.one_run(request.user, run_id), request.user))


class CancelView(_Management):
    def post(self, request, run_id):
        run.cancel(flows.one_run(request.user, run_id).id)
        return Response(_whole(flows.one_run(request.user, run_id), request.user))


class AgainView(_Management):
    def post(self, request, run_id):
        return Response(_row(flows.again(request.user, run_id), request.user), status=201)


def _links(user, runs):
    """`{ID: {id, ref}}` for those of the items that this person may open, whoever the flow ran as."""
    ids = {each.issue_id for each in runs if each.issue_id}
    visible = access.visible_issue_ids(user.id, ids) if ids else ()
    rows = Issue.objects.filter(id__in=visible).select_related("project")
    return {row.id: {"id": row.id, "ref": f"{row.project.identifier}-{row.sequence_id}"} for row in rows}


def _row(row, user, links=None):
    links = _links(user, [row]) if links is None else links
    return {
        "id": row.id,
        "flow": row.rule_id,
        "source": row.source,
        "status": row.status,
        "error": texts.error(row.error, "", i18n.locale_of(user)),
        "preview": row.preview,
        "until": row.until,
        "author": {"id": row.author_id, "display_name": row.author.display_name},
        "version": row.version.number,
        "depth": row.depth,
        "item": links.get(row.issue_id),
        "started_at": row.started_at,
        "finished_at": row.finished_at,
        "due_at": row.due_at,
    }


def _whole(row, user):
    """What each step took and gave is for the person whose rights the run had. Others see how far it came."""
    private, locale = row.author_id != user.id, i18n.locale_of(user)
    trigger = {
        "node": row.trigger_node,
        "path": "",
        "attempt": 0,
        "status": "done",
        "port": steps.NEXT,
        "input": None,
        "output": None if private else row.input,
        "error": None,
        "started_at": row.started_at,
        "finished_at": row.started_at,
        "due_at": None,
    }
    rows = Step.objects.filter(run=row).order_by("started_at", "id")
    found = _together(rows.defer("input", "output"), locale) if private else [_step(each, locale) for each in rows]
    shown = not private or rules.shows_nothing_hidden(user.id, [row.version.graph], {})
    return {
        **_row(row, user),
        "graph": row.version.graph if shown else None,
        "steps": [] if row.input is None else [trigger, *found],
        "private": private,
    }


def _step(row, locale):
    return {
        "node": row.node,
        "path": row.path,
        "attempt": row.attempt,
        "status": row.status,
        "port": row.port,
        "input": row.input,
        "output": row.output,
        "error": texts.error(row.error, row.error_text, locale),
        "started_at": row.started_at,
        "finished_at": row.finished_at,
        "due_at": row.due_at,
    }


def _together(rows, locale):
    """One line for each step. How often a loop went round would tell how much its author can see."""
    by_node = defaultdict(list)
    for row in rows:
        by_node[row.node].append(row)
    found = []
    for node, each in by_node.items():
        kinds = {row.status for row in each}
        status = next(status for status in ("failed", "running", "waiting", "done") if status in kinds)
        last = next(row for row in reversed(each) if row.status == status)
        ends = [row.finished_at for row in each]
        found.append(
            {
                "node": node,
                "path": "",
                "attempt": 0,
                "status": status,
                "port": None,
                "input": None,
                "output": None,
                "error": texts.error(last.error, "", locale),
                "started_at": each[0].started_at,
                "finished_at": None if None in ends else max(ends),
                "due_at": last.due_at,
            }
        )
    return found


class HookView(PzAPIView):
    """For other programs. They have no session, and what they know is the address."""

    access_rule = "open"
    authentication_classes = []
    # Each address has a limit of its own. Many programs can call from one place.
    throttle_classes = []

    def post(self, request, key):
        return Response(webhooks.receive(key, request._request), status=202)


class ApprovalsView(PzAPIView):
    access_rule = "custom"

    def get(self, request):
        return Response({"results": approvals.of(request.user)})


class ApprovalView(PzAPIView):
    access_rule = "custom"

    def get(self, request, approval_id):
        return Response(approvals.show(approvals.one(request.user, approval_id), request.user))

    def post(self, request, approval_id):
        return Response(approvals.show(approvals.answer(request.user, approval_id, request.data), request.user))
