# SPDX-License-Identifier: AGPL-3.0-only

"""Who may open a request: the one rule. `Request.objects.visible_to` applies it, and no address asks anything else."""

from functools import reduce
from operator import or_

from django.db.models import Case, Exists, OuterRef, Q, Value, When

from orgdesk.core.permissions import (
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    ORG_REQUESTS_READ_SHARED,
    ORGANIZATION,
    TYPE_REQUESTS_READ,
)
from orgdesk.org import access, people
from orgdesk.org.access import compare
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
    """A draft belongs to who writes it. So every line but the first needs the time when the request was sent.

    The lines of a permission ask for it on the request's type, where `held` has counted the roles given on the type,
    its folder and its department. `type.requests.read` counts only from a role on the very type (design 5.3).
    """
    sent = Q(submitted_at__isnull=False)
    asked = Assignment.objects.asked(user_id).filter(state__in=APPROVES, request=OuterRef("pk"))
    admin = sent if access.can(user_id, ORG_REQUESTS_READ_SHARED, {ORGANIZATION: True}) else NOBODY

    def where(permission):
        return Q(type__in=access.types_with(user_id, permission))

    return {
        "requester": Q(requester=user_id) | Q(submitted_by=user_id),
        "approver": sent & Q(Exists(asked)),
        # Not before it is open: what was rejected or cancelled on the way never reaches the one who does the work.
        "resolver": sent & Q(opened_at__isnull=False) & where(DEPT_REQUESTS_RESOLVE),
        "viewer": sent & where(TYPE_REQUESTS_READ),
        "manager": sent & where(DEPT_REQUESTS_READ_ALL),
        "admins_can_read": admin & Q(admins_can_read=True),
        "shared_with_admins": admin & Q(shared_with_admins_at__isnull=False),
        "emergency": sent & Q(issue__in=emergency_access(user_id).values("issue")),
    }


@access.register_queue_rule
def _visible_ids(user_id, issue_ids):
    return set(Request.objects.visible_to(user_id).filter(issue__in=issue_ids).values_list("issue", flat=True))


@compare.register("request")
def _compared(user_id):
    return [(id, None) for id in Request.objects.visible_to(user_id).values_list("pk", flat=True)]
