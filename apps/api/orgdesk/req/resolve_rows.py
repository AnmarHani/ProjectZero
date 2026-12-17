# SPDX-License-Identifier: AGPL-3.0-only

"""What is shown to those who resolve requests: their list, its tab on "Your work", and what they may do."""

from django.db.models import Q
from django.db.models.functions import Lower

from orgdesk.core import i18n, worktabs
from orgdesk.core.permissions import DEPARTMENT, DEPT_REQUESTS_RESOLVE
from orgdesk.org import access, audience, people
from orgdesk.req import actions, detail, rows, types
from orgdesk.req.content import assignee
from orgdesk.req.models import Request, RequestType, Status
from orgdesk.req.service import lifecycle
from orgdesk.req.service.drafts import is_theirs

Standard = Status.Standard

# Whoever asked for it has to answer.
WAITS_FOR_REQUESTER = {Standard.WAITING_FOR_REQUESTER, Standard.RESOLVED}


def to_resolve(user_id):
    """What the person has and did not resolve yet, then what nobody has taken. Of each the oldest first."""
    is_free = Q(~assignee.taken(), status__standard=Standard.OPEN)
    return (
        Request.objects.visible_to(user_id)
        .filter(type__in=_types_of(user_id), status__standard__in=lifecycle.IN_WORK)
        .annotate(is_mine=assignee.taken(assignee=user_id))
        .filter(Q(is_mine=True) | is_free)
        .order_by("-is_mine", "opened_at", "pk")
    )


def mark(found, user_id):
    """Tell the two parts of the list apart, in the rows of it."""
    for row in found:
        is_mine = user_id in row["assignee_ids"]
        row["od"] |= {"group": "mine" if is_mine else "unassigned", "can_take": not is_mine}


def _types_of(user_id):
    """As `types.resolvers`, asked the other way round."""
    there = [place[DEPARTMENT] for place in access.places_with(user_id, DEPT_REQUESTS_RESOLVE)]
    return RequestType.objects.filter(resolver_audience__in=audience.audiences_of(user_id), department__in=there)


def _tab(user_id):
    if not _types_of(user_id).exists():
        return None
    count = to_resolve(user_id).count()
    return {"count": count, "sidebar": count}


worktabs.register("to-resolve", _tab)


@rows.register_od
def _whose_turn(requests, user_id):
    return {
        request.pk: {"waiting_for": [rows.person(request.requester)] if request.requester else []}
        for request in requests
        if request.status.standard in WAITS_FOR_REQUESTER
    }


@actions.provider
def _actions(request, user_id, lines):
    standard = request.status.standard
    if standard == Standard.RESOLVED:
        found = {"confirm", "reopen"} if is_theirs(request, user_id) else set()
        return found | ({"set_status"} if _statuses(request, user_id) else set())
    if standard not in lifecycle.IN_WORK:
        return set()
    found = {"take"} if standard == Standard.OPEN and "resolver" in lines else set()
    if lifecycle.manages(request, user_id):
        found |= {"assign", "set_priority"}
    if lifecycle.has(request, user_id):
        found |= {"release"}
    if _statuses(request, user_id):
        found |= {"set_status", "resolve"}
    return found


@detail.register_od
def _choices(requests, user_id):
    """What the two lists on the page of a request offer. The present status is one of them."""
    [request] = requests
    locale, assignable = i18n.current_locale(), []
    if lifecycle.manages(request, user_id):
        able = people.active().filter(id__in=types.resolvers(request.type))
        assignable = [rows.person(user) for user in able.order_by(Lower("display_name"), "id")]
    offered = Status.objects.filter(
        department=request.department_id, is_system=True, standard__in=_statuses(request, user_id)
    )
    statuses = [
        {"standard": status.standard, "label": i18n.label(status.name_en, status.name_ar, locale)}
        for status in offered.order_by("position")
    ]
    return {request.pk: {"assignable": assignable, "statuses": statuses}}


def _statuses(request, user_id):
    """Those that the person may choose now."""
    is_working = request.status.standard in lifecycle.WORKING
    return lifecycle.WORKING if is_working and lifecycle.may_work(request, user_id) else ()
