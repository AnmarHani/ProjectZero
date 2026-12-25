# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The requests a department works on. Every filter starts from the same visible rows."""

from datetime import datetime
from uuid import UUID

from django.contrib.postgres.aggregates import ArrayAgg
from django.contrib.postgres.expressions import ArraySubquery
from django.db.models import Case, Count, Exists, F, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce, JSONObject, Lower
from django.utils import timezone

from projectzero.core import i18n
from projectzero.core.calendar import calendars_of, working_minutes_between
from projectzero.core.errors import NotFound
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_REQUESTS_ASSIGN,
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    FOLDER,
    ORGANIZATION,
    TYPE,
    TYPE_REQUEST,
    TYPE_REQUESTS_READ,
)
from projectzero.org import access
from projectzero.req import detail, queues, rows, team_commands
from projectzero.req.models import Assignment, Request, Status, Step, Target
from projectzero.req.service import lifecycle
from plane.db.models import IssueAssignee

Standard = Status.Standard
STATUSES = (Standard.WAITING_FOR_APPROVAL, Standard.OPEN, Standard.IN_PROGRESS, Standard.RESOLVED)
FILTERS = ("all", *STATUSES, "late")


def scope(user_id, department_id):
    visible = Request.objects.visible_to(user_id).filter(department_id=department_id, submitted_at__isnull=False)
    place = {DEPARTMENT: department_id}
    local = access.roles_within(user_id, place, kinds=(TYPE, FOLDER)) - access.roles_at(user_id, {ORGANIZATION: True})
    # An organization-only role reaches the tree but may confer no permission in this department.
    if (
        not local
        and not access.anywhere_in(user_id, {TYPE_REQUEST, TYPE_REQUESTS_READ}, place)
        and not visible.exists()
    ):
        raise NotFound()
    return of_readers(user_id, visible)


def of_readers(user_id, visible):
    """Of what the person may open, the requests that they manage, read or resolve."""
    read = access.types_with(user_id, DEPT_REQUESTS_READ_ALL) | access.types_with(user_id, TYPE_REQUESTS_READ)
    resolve = access.types_with(user_id, DEPT_REQUESTS_RESOLVE)
    # A resolver who also requested or approved one of these must still wait for it to open in this list.
    visible = visible.filter(submitted_at__isnull=False).exclude(status__standard=Standard.DRAFT)
    return visible.filter(Q(type_id__in=read) | Q(type_id__in=resolve, opened_at__isnull=False))


def with_wait(found, current, clocks, now):
    """Whether it is late, and since when it waits: for the current approval step, or for somebody to resolve it."""
    current = current.filter(request_id=OuterRef("pk"), cycle=OuterRef("cycle"))
    late_clock = clocks.filter(request_id=OuterRef("pk"), completed_at=None, paused_at=None, due_at__lt=now)
    return found.annotate(
        is_late=Exists(current.filter(escalate_at__lte=now)) | Exists(late_clock),
        since=Coalesce(Subquery(current.values("activated_at")[:1]), F("opened_at"), F("submitted_at")),
    )


def rights(user_id):
    return user_id, access.types_with(user_id, DEPT_REQUESTS_RESOLVE), access.types_with(user_id, DEPT_REQUESTS_ASSIGN)


def row(request, rights, assignees, locale, step=None, target=None):
    """Shared with To resolve, where Plane's own row keys are also needed."""
    user_id, resolving, assigning = rights
    standard, item_type = request.status.standard, request.type.item_type
    can = []
    if standard == Standard.OPEN and not assignees and request.type_id in resolving and request.may_take:
        can.append("take")
    if standard in lifecycle.IN_WORK and request.type_id in assigning:
        can.append("assign")
    # As the status menu on the request: whoever manages it, or has it and still resolves its type.
    has = request.type_id in resolving and any(str(person["id"]) == str(user_id) for person in assignees)
    if standard in lifecycle.WORKING and (request.type_id in assigning or has):
        can.append("status")

    def label(item):
        return i18n.label(item.name_en, item.name_ar, locale)

    return {
        "id": request.pk,
        "ref": queues.number(request.issue),
        "name": request.issue.name,
        "priority": request.issue.priority,
        "type": {
            "id": request.type_id,
            "label": label(item_type),
            "category": item_type.category,
            "logo_props": item_type.issue_type.logo_props,
        },
        "status": {"id": request.status_id, "standard": standard, "label": label(request.status)},
        "step": step,
        "requester": rows.person(request.requester),
        "assignees": assignees,
        "team": rows.team(request, locale),
        "target": target,
        # For the calendar: the day the shown time target ends, or else the day it was sent.
        "due_at": (request.service_target or {}).get("due"),
        "submitted_at": request.submitted_at,
        "can": can,
    }


def _with_details(found, user_id, current):
    """Only ask for names on this page, without joining them into the counts or multiplying request rows."""
    assigned = IssueAssignee.objects.filter(issue_id=OuterRef("pk")).order_by("created_at", "id")
    assigned = assigned.annotate(person=JSONObject(id="assignee_id", display_name="assignee__display_name"))
    cycle = Step.objects.visible_to(user_id).filter(request_id=OuterRef("request_id"), cycle=OuterRef("cycle"))
    total = cycle.values("request_id").annotate(total=Count("id")).values("total")
    waiting = Q(assignments__state=Assignment.State.WAITING, assignments__approver_id__isnull=False)
    current = current.annotate(
        names=ArrayAgg(
            "assignments__approver__display_name",
            filter=waiting,
            order_by=Lower("assignments__approver__display_name"),
            default=Value([]),
        )
    ).annotate(
        detail=JSONObject(
            number="number",
            of=Subquery(total),
            en="name_en",
            ar="name_ar",
            since="activated_at",
            due="escalate_at",
            waiting_for="names",
        )
    )
    return (
        found.select_related(
            "issue__project",
            "issue__pz_team_work__team",
            "type__item_type__issue_type",
            "requester",
            "status",
            "department",
        )
        .only(
            "issue__project__identifier",
            "issue__pz_team_work__team__name_en",
            "issue__pz_team_work__team__name_ar",
            "issue__sequence_id",
            "issue__priority",
            "issue__name",
            "type__item_type__name_en",
            "type__item_type__name_ar",
            "type__item_type__category",
            "type__item_type__issue_type__logo_props",
            "requester__display_name",
            "status__standard",
            "status__name_en",
            "status__name_ar",
            "department__calendar_id",
            "submitted_at",
        )
        .annotate(
            may_take=team_commands.available(user_id),
            assigned=ArraySubquery(assigned.values("person")),
            active_step=Subquery(current.values("detail")[:1]),
        )
    )


def _step(detail, now, calendar, locale):
    if not detail:
        return None
    due = detail.pop("due")
    name = i18n.label(detail.pop("en"), detail.pop("ar"), locale)
    late = None
    if due and (end := datetime.fromisoformat(due)) <= now:
        late = working_minutes_between(end, now, calendar)
    return {**detail, "name": name, "late_minutes": late}


def service_targets(user_id):
    return Target.objects.visible_to(user_id).filter(request_id=OuterRef("pk"))


def with_service_target(found, clocks):
    """Show the nearest running deadline before a paused or completed one."""
    running = Q(completed_at__isnull=True, paused_at__isnull=True, due_at__isnull=False)
    paused = Q(completed_at__isnull=True, paused_at__isnull=False)
    selected = (
        clocks.filter(running | paused | Q(met=True))
        .annotate(
            order=Case(When(running, then=Value(0)), When(paused, then=Value(1)), default=Value(2)),
            detail=JSONObject(
                kind="kind",
                due="due_at",
                warn="warn_at",
                calendar="calendar_id",
                paused="paused_at",
                met="met",
                remaining="remaining_minutes",
            ),
        )
        .order_by("order", F("due_at").asc(nulls_last=True), "kind")
    )
    return found.annotate(service_target=Subquery(selected.values("detail")[:1]))


def calendars_for(batch, extra_ids=()):
    return calendars_of({*extra_ids, *(UUID(item.service_target["calendar"]) for item in batch if item.service_target)})


def service_target(detail, now, calendars):
    if not detail:
        return None
    kind = "respond" if detail["kind"] == Target.Kind.RESPONSE else "resolve"
    if detail["met"]:
        return {"kind": kind, "state": "met", "minutes": 0}
    if detail["paused"]:
        return {"kind": kind, "state": "paused", "minutes": detail["remaining"] or 0}
    due = datetime.fromisoformat(detail["due"])
    calendar = calendars[UUID(detail["calendar"])]
    if due < now:
        return {"kind": kind, "state": "late", "minutes": working_minutes_between(due, now, calendar)}
    state = "at_risk" if detail["warn"] and datetime.fromisoformat(detail["warn"]) <= now else "scheduled"
    return {"kind": kind, "state": state, "minutes": working_minutes_between(now, due, calendar)}


def statuses(department_id, locale):
    """The department's own, in their order, for the columns of a board. Drafts are never listed."""
    found = Status.objects.filter(department=department_id).exclude(standard=Standard.DRAFT).order_by("position")
    return [
        {"id": one.id, "standard": one.standard, "label": i18n.label(one.name_en, one.name_ar, locale)} for one in found
    ]


@detail.register_pz
def _target(requests, user_id):
    """On its page the same time target as in its row."""
    found = Request.objects.visible_to(user_id).filter(pk__in=[one.pk for one in requests]).only("pk")
    batch = [item for item in with_service_target(found, service_targets(user_id)) if item.service_target]
    now, calendars = timezone.now(), calendars_for(batch)
    return {item.pk: {"target": service_target(item.service_target, now, calendars)} for item in batch}


def page(found, user_id, locale, *, filter, cursor, per_page, type=None, team=None):
    now = timezone.now()
    if type:
        found = found.filter(type_id=type)
    if team:
        found = found.filter(issue__pz_team_work__team=team)
    current = Step.objects.visible_to(user_id).filter(
        request_id=OuterRef("pk"), cycle=OuterRef("cycle"), state=Step.State.ACTIVE
    )
    clocks = service_targets(user_id)
    found = with_wait(found, current, clocks, now)
    filters = {key: Q(status__standard=key) for key in STATUSES} | {"late": Q(is_late=True)}
    counts = found.aggregate(
        all=Count("pk"), **{key: Count("pk", filter=condition) for key, condition in filters.items()}
    )
    if filter != "all":
        found = found.filter(filters[filter])
    found = _with_details(with_service_target(found, clocks), user_id, current).order_by("-is_late", "since", "pk")
    end = cursor + per_page
    batch = list(found[cursor : end + 1])
    calendars = calendars_for(
        batch, (item.department.calendar_id for item in batch if item.is_late and item.active_step)
    )
    allowed = rights(user_id)
    return {
        "counts": counts,
        "results": [
            row(
                item,
                allowed,
                item.assigned,
                locale,
                _step(item.active_step, now, calendars.get(item.department.calendar_id), locale),
                service_target(item.service_target, now, calendars),
            )
            for item in batch[:per_page]
        ],
        "next_cursor": str(end) if len(batch) > per_page else None,
    }
