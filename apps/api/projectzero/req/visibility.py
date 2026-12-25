# SPDX-License-Identifier: AGPL-3.0-only

"""Who may open a request: the one rule. `Request.objects.visible_to` applies it, and no address asks anything else."""

from functools import reduce
from operator import or_

from django.db.models import Case, Exists, OuterRef, Q, Value, When

from projectzero.core import hooks
from projectzero.core.permissions import (
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    ORG_REQUESTS_READ_SHARED,
    ORGANIZATION,
    TYPE_REQUESTS_READ,
)
from projectzero.org import access, emergency, people, service_accounts
from projectzero.org.access import compare
from projectzero.org.access.read import emergency_access
from projectzero.req.models import Assignment, Request

NOBODY = Q(pk__in=[])

State = Assignment.State
# Whoever was asked keeps access after the decision, also after one that somebody else made.
APPROVES = (State.WAITING, State.DECIDED, State.SUPERSEDED)


def predicate(user_id, *, include_emergency=True):
    """Any line is enough. Whoever is deactivated opens nothing, not even their own requests."""
    allowed = _lines(user_id)
    if not include_emergency:
        # An emergency read is for that person alone. It cannot enable unattended work.
        del allowed["emergency"]
    return Q(Exists(people.with_service_accounts().filter(id=user_id))) & reduce(or_, allowed.values())


def lines(user_id, request):
    """The names of the lines through which the person may open this request."""
    asked = _lines(user_id)
    checks = [Case(When(line, then=Value(True)), default=Value(False)) for line in asked.values()]
    answers = Request.objects.visible_to(user_id).filter(pk=request.pk).values_list(*checks).first()
    return {name for name, holds in zip(asked, answers or ()) if holds}


def _lines(user_id):
    """A draft belongs to who writes it, also when it is for somebody else. So every line but the first needs the time
    when the request was sent.

    The lines of a permission ask for it on the request's type, where `held` has counted the roles given on the type,
    its folder and its department. `type.requests.read` counts only from a role on the very type.
    """
    sent = Q(submitted_at__isnull=False)
    asked = Assignment.objects.asked(user_id).filter(state__in=APPROVES, request=OuterRef("pk"))
    stands_in = Assignment.objects.stood_in().filter(stand_in=user_id, request=OuterRef("pk"))
    accounts = service_accounts.looked_after_by(user_id)
    admin = sent if access.can(user_id, ORG_REQUESTS_READ_SHARED, {ORGANIZATION: True}) else NOBODY

    def where(permission):
        return Q(type__in=access.types_with(user_id, permission))

    return {
        "requester": Q(submitted_by=user_id) | sent & (Q(requester=user_id) | Q(submitted_by__in=accounts)),
        "approver": sent & Q(Exists(asked)),
        "stand_in": sent & Q(Exists(stands_in)),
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


def sent(number):
    """A request that was sent, by its number, for what an org admin does without opening it. That is recorded with the
    reason. A draft is unknown to them like to everybody else."""
    code, _, sequence = number.upper().rpartition("-")
    if not emergency.NUMBER.fullmatch(number):
        return None
    found = Request.objects.system("find it for an org admin who gives a reason").filter(submitted_at__isnull=False)
    return found.filter(department__code=code, issue__sequence_id=sequence).select_related("issue__project").first()


def _item_of(number):
    found = sent(number)
    return found and found.issue


hooks.register("sent_request", _item_of)


def lent(user, request, part=False):
    """The emergency access through which somebody reads it who has no other way to. Each reading is recorded, and what
    its page reads beside the request, `part`, is one reading with it."""
    return emergency.use(user, request.issue, part) if lines(user.id, request) == {"emergency"} else None
