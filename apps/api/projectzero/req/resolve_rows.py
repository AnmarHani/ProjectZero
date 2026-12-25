# SPDX-License-Identifier: AGPL-3.0-only

"""What is shown to those who resolve requests: their list, its tab on "Your work", and what they may do."""

from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from projectzero.core import i18n, worktabs
from projectzero.core.permissions import DEPT_REQUESTS_RESOLVE
from projectzero.items import team_work
from projectzero.org import access, people
from projectzero.org.access import compare
from projectzero.req import actions, department_requests, detail, rows, team_commands, types
from projectzero.req.content import assignee
from projectzero.req.models import Request, RequestType, Status
from projectzero.req.service import lifecycle, sharing
from projectzero.req.service.drafts import is_theirs

Standard = Status.Standard

# Whoever asked for it has to answer.
WAITS_FOR_REQUESTER = {Standard.WAITING_FOR_REQUESTER, Standard.RESOLVED}


def to_resolve(user_id):
    """What the person has and did not resolve yet, then what nobody has taken. Of each the oldest first."""
    is_free = Q(~assignee.taken(), status__standard=Standard.OPEN) & team_commands.available(user_id)
    return (
        Request.objects.visible_to(user_id)
        .filter(type__in=types_of(user_id), status__standard__in=lifecycle.IN_WORK)
        .annotate(is_mine=assignee.taken(assignee=user_id))
        .filter(Q(is_mine=True) | is_free)
        .order_by("-is_mine", "opened_at", "pk")
    )


def listed(requests, user_id):
    """Retain the native Plane fields and add the same flat keys as the department page."""
    rights, locale = department_requests.rights(user_id), i18n.current_locale()
    now = timezone.now()

    def extra(found):
        calendars = department_requests.calendars_for(found)
        return {
            request.pk: department_requests.row(
                request,
                rights,
                list(map(rows.person, rows.assignees(request))),
                locale,
                target=department_requests.service_target(request.service_target, now, calendars),
            )
            for request in found
        }

    clocks = department_requests.service_targets(user_id)
    requests = department_requests.with_service_target(requests, clocks)
    return rows.rows(requests.annotate(may_take=team_commands.available(user_id)), user_id, extra=extra)


def mark(found, user_id):
    """Tell the two parts of the list apart, in the rows of it."""
    for row in found:
        is_mine = user_id in row["assignee_ids"]
        row["pz"] |= {"group": "mine" if is_mine else "unassigned", "can_take": not is_mine, "target": row["target"]}


def types_of(user_id):
    """As `types.resolvers`, asked the other way round."""
    return RequestType.objects.filter(id__in=access.types_with(user_id, DEPT_REQUESTS_RESOLVE))


@compare.register("resolves")
def _compared(user_id):
    return types_of(user_id).values_list("id", "department_id")


def _tab(user_id):
    if not types_of(user_id).exists():
        return None
    count = to_resolve(user_id).count()
    return {"count": count, "sidebar": count}


worktabs.register("to-resolve", _tab)


@rows.register_pz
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
    found = set()
    if lifecycle.manages(request, user_id):
        found |= {"assign", "set_priority", "give_to_team"}
    if lifecycle.has(request, user_id):
        found |= {"release", "leave"}
    elif "resolver" in lines and team_work.may_take(user_id, request.pk):
        if assignee.of(request):
            found.add("join")
        elif standard == Standard.OPEN:
            found.add("take")
    if _statuses(request, user_id):
        found |= {"set_status", "resolve"}
    return found


@actions.provider
def _may_share(request, user_id, lines):
    """Where the type is open to the org admins anyway, there is nothing to share."""
    if request.admins_can_read or not sharing.may_share(request, user_id):
        return set()
    return {"unshare" if request.shared_with_admins_at else "share"}


@detail.register_pz
def _choices(requests, user_id):
    """What the two lists on the page of a request offer. The present status is one of them."""
    [request] = requests
    locale, assignable = i18n.current_locale(), []
    if lifecycle.manages(request, user_id):
        able = people.active().filter(id__in=types.resolvers(request.type))
        assignable = [rows.person(user) for user in able.order_by(Lower("display_name"), "id")]
    offered = Status.objects.filter(department=request.department_id, standard__in=_statuses(request, user_id))
    statuses = [
        {
            "id": status.id,
            "state_id": status.state_id,
            "standard": status.standard,
            "label": i18n.label(status.name_en, status.name_ar, locale),
        }
        for status in offered.order_by("position")
    ]
    return {request.pk: {"assignable": assignable, "statuses": statuses}}


def _statuses(request, user_id):
    """Those that the person may choose now."""
    is_working = request.status.standard in lifecycle.WORKING
    return lifecycle.WORKING if is_working and lifecycle.may_work(request, user_id) else ()
