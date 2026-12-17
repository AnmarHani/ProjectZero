# SPDX-License-Identifier: AGPL-3.0-only

"""Who may open a request: the one rule. `Request.objects.visible_to` applies it, and no address asks anything else."""

from functools import reduce
from operator import or_

from django.db.models import Case, Exists, OuterRef, Q, Value, When

from orgdesk.core.permissions import (
    DEPARTMENT,
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    ORG_REQUESTS_READ_SHARED,
    ORGANIZATION,
)
from orgdesk.org import access, audience, people
from orgdesk.org.access.read import emergency_access
from orgdesk.req.models import Assignment, Request

NOBODY = Q(pk__in=[])

State = Assignment.State
# Whoever was asked keeps access after the decision, also after one that somebody else made.
APPROVES = (State.WAITING, State.DECIDED, State.SUPERSEDED)


def predicate(user_id):
    """Any line is enough. Whoever is deactivated opens nothing, not even their own requests."""
    return Q(Exists(people.active().filter(id=user_id))) & reduce(or_, _lines(user_id).values())


def lines(user_id, request):
    """The names of the lines through which the person may open this request."""
    asked = _lines(user_id)
    checks = [Case(When(line, then=Value(True)), default=Value(False)) for line in asked.values()]
    answers = Request.objects.visible_to(user_id).filter(pk=request.pk).values_list(*checks).first()
    return {name for name, holds in zip(asked, answers or ()) if holds}


def _lines(user_id):
    """A draft belongs to who writes it. So every line but the first needs the time when the request was sent."""
    audiences = audience.audiences_of(user_id)
    sent = Q(submitted_at__isnull=False)
    asked = Assignment.objects.asked(user_id).filter(state__in=APPROVES, request=OuterRef("pk"))
    admin = sent if access.can(user_id, ORG_REQUESTS_READ_SHARED, {ORGANIZATION: True}) else NOBODY

    def where(permission):
        return Q(department__in=[place[DEPARTMENT] for place in access.places_with(user_id, permission)])

    return {
        "requester": Q(requester=user_id) | Q(submitted_by=user_id),
        "approver": sent & Q(Exists(asked)),
        # Not before it is open: what was rejected or cancelled on the way never reaches the one who does the work.
        "resolver": sent
        & Q(opened_at__isnull=False, type__resolver_audience__in=audiences)
        & where(DEPT_REQUESTS_RESOLVE),
        "viewer": sent & Q(type__viewer_audience__in=audiences),
        "manager": sent & where(DEPT_REQUESTS_READ_ALL),
        "admins_can_read": admin & Q(admins_can_read=True),
        "shared_with_admins": admin & Q(shared_with_admins_at__isnull=False),
        "emergency": sent & Q(issue__in=emergency_access(user_id).values("issue")),
    }


@access.register_queue_rule
def _visible_ids(user_id, issue_ids):
    return set(Request.objects.visible_to(user_id).filter(issue__in=issue_ids).values_list("issue", flat=True))
