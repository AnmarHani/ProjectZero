# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Team commands for requests. A team limits who may take or join without granting access."""

from django.db.models import Q

from projectzero.core import i18n
from projectzero.core.errors import Conflict, Refused
from projectzero.core.permissions import DEPT_REQUESTS_RESOLVE, TYPE
from projectzero.items import team_work
from projectzero.org import access
from projectzero.org.models import TeamMember
from projectzero.req import events, queues, types
from projectzero.req.content import assignee
from projectzero.req.models import Request, Status
from projectzero.req.service import lifecycle
from projectzero.req.service.base import locked


def available(user_id):
    """The membership part of take and join, for a queryset of requests."""
    teams = TeamMember.objects.filter(user_id=user_id).values("team")
    return Q(issue__pz_team_work=None) | Q(issue__pz_team_work__team__in=teams)


def give_to_team(user, request_id, team):
    with locked(request_id, user.id) as request:
        lifecycle._check_manages(request, user)
        lifecycle._check_in_work(request)
        team_work.set_team(user, request.issue, team, {TYPE: request.type_id}, number=queues.number(request.issue))
    return request


def join(user, request_id):
    with locked(request_id, user.id) as request:
        if user.id not in types.resolvers(request.type) or not team_work.may_take(user.id, request.pk):
            raise Refused()
        lifecycle._check_in_work(request)
        current = assignee.all_of(request)
        if user in current:
            return request
        if not current:
            raise Conflict("assignment_changed", message_key="team_work.assignment_changed")
        with lifecycle._recorded("request.assigned", request, user):
            assignee.replace(request, [*current, user], user)
        events.emit("assigned", request, user, resolver=user, previous=None)
    return request


def leave(user, request_id):
    return lifecycle.release(user, request_id)


def own_rows(user, issue_ids):
    """For My teams. The caller also checks the team's membership and the grant on each type."""
    visible = Request.objects.visible_to(user.id).filter(pk__in=issue_ids, status__standard__in=lifecycle.IN_WORK)
    visible = list(visible.select_related("department", "issue__project", "issue__state", "status"))
    assigned = team_work.assignees([request.pk for request in visible])
    resolving = access.types_with(user.id, DEPT_REQUESTS_RESOLVE)
    locale = i18n.current_locale()

    def label(item):
        return i18n.label(item.name_en, item.name_ar, locale)

    result = {}
    for request in visible:
        item = request.issue
        people = assigned[request.pk]
        can = []
        if request.type_id in resolving:
            if any(person["id"] == user.id for person in people):
                can.append("leave")
            elif people:
                can.append("join")
            elif request.status.standard == Status.Standard.OPEN:
                can.append("take")
        result[request.pk] = {
            "kind": "request",
            "id": request.pk,
            "type_id": request.type_id,
            "ref": queues.number(item),
            "name": item.name,
            "place": {"kind": "department", "id": request.department_id, "label": label(request.department)},
            "status": {"group": item.state.group, "label": label(request.status)},
            "assignees": people,
            "target": None,
            "due": item.target_date,
            "can": can,
        }
    return result
