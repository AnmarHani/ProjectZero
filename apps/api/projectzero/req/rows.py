# SPDX-License-Identifier: AGPL-3.0-only

"""Requests in the shape of Plane's work item rows, so that Plane's own lists can draw them. What only a request has is
under `pz`."""

from django.db.models import Q

from projectzero.core import i18n
from projectzero.org import automation_account, service_accounts
from projectzero.req import queues
from projectzero.req.models import Request, Status
from projectzero.req.service.drafts import is_theirs

Standard = Status.Standard

# It is the requester's turn.
NEEDS_YOU = {Standard.CHANGES_REQUESTED, Standard.WAITING_FOR_REQUESTER, Standard.RESOLVED}
OVER = {Standard.CLOSED, Standard.REJECTED, Standard.CANCELLED}

_more = []


def register_pz(fn):
    """`fn(requests, user_id)` returns `{request.pk: {key: value}}` for the `pz` of each row, where it adds keys or
    replaces them. It gets all requests of the list at once, so that it needs no query for each."""
    _more.append(fn)
    return fn


def mine(user_id):
    """What the person asked for or is still writing, and what they look after for a service account, the newest
    first."""
    theirs = Q(requester=user_id) | Q(submitted_by=user_id)
    theirs |= Q(submitted_by__in=service_accounts.looked_after_by(user_id))
    return Request.objects.visible_to(user_id).filter(theirs).order_by("-created_at", "pk")


def rows(requests, user_id, *, extra=None):
    """One row per visible request. Load any extra flat fields once for the page, keyed by request ID."""
    found = list(
        requests.select_related(
            "issue__project",
            "issue__pz_team_work__team",
            "type__item_type__issue_type",
            "department",
            "status",
            "requester",
        ).prefetch_related("issue__issue_assignee__assignee")
    )
    locale = i18n.current_locale()
    more = [fn(found, user_id) for fn in _more]
    extra_rows = extra(found) if extra else {}
    return [
        {
            **_of_plane(request),
            **extra_rows.get(request.pk, {}),
            "pz": merge(_of_ours(request, user_id, locale), *(each.get(request.pk) for each in more)),
        }
        for request in found
    ]


def merge(pz, *more):
    for keys in more:
        pz |= keys or {}
    return pz


def person(user):
    return user and {"id": user.id, "display_name": automation_account.called(user)}


def _of_plane(request):
    item = request.issue
    return {
        "id": item.id,
        "name": item.name,
        "state_id": item.state_id,
        "priority": item.priority,
        "sequence_id": item.sequence_id,
        "project_id": item.project_id,
        "assignee_ids": [user.id for user in assignees(request)],
        "start_date": item.start_date,
        "target_date": item.target_date,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "created_by": item.created_by_id,
        "type_id": item.type_id,
        # No address of ours adds one of these to a request yet.
        "label_ids": [],
        "sub_issues_count": 0,
        "attachment_count": 0,
        "link_count": 0,
    }


def _of_ours(request, user_id, locale):
    def label(named):
        return i18n.label(named.name_en, named.name_ar, locale)

    assigned = list(map(person, assignees(request)))
    department, status, item_type = request.department, request.status, request.type.item_type
    return {
        "number": queues.number(request.issue),
        "status": {"standard": status.standard, "label": label(status), "phrase": label(status)},
        "group": _group(request, user_id),
        "type": {"id": request.type_id, "label": label(item_type), "icon": item_type.issue_type.logo_props},
        "department": {"id": department.id, "code": department.code, "label": label(department)},
        "requester": person(request.requester),
        "team": team(request, locale),
        "assignee": next(iter(assigned), None),
        "assignees": assigned,
        "waiting_for": assigned if status.standard == Standard.IN_PROGRESS else [],
        "step": None,
        "target": None,
        "cycle": request.cycle,
    }


def team(request, locale):
    if work := getattr(request.issue, "pz_team_work", None):
        return {"id": work.team_id, "label": i18n.label(work.team.name_en, work.team.name_ar, locale)}
    return None


def assignees(request):
    given = sorted(request.issue.issue_assignee.all(), key=lambda row: (row.created_at, row.id))
    return [row.assignee for row in given]


def _group(request, user_id):
    standard = request.status.standard
    if standard == Standard.DRAFT:
        return "draft"
    if standard in OVER:
        return "closed"
    return "needs_you" if standard in NEEDS_YOU and is_theirs(request, user_id) else "under_way"
