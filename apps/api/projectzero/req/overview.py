# SPDX-License-Identifier: AGPL-3.0-only

"""How many requests there are and how long they wait: numbers of every type for org admins, who may open none of them,
and for each person the departments whose requests they read."""

from datetime import timedelta

from django.db.models import Count, F, Q
from django.utils import timezone

from projectzero.core import i18n
from projectzero.req import department_requests, queues
from projectzero.req.models import Request, RequestType, Status, Step, Target

Standard = Status.Standard
OLD = timedelta(days=7)
WAITING = (Standard.WAITING_FOR_APPROVAL, Standard.CHANGES_REQUESTED)
# Waiting for the requester is work that has begun.
GOING_ON = (Standard.IN_PROGRESS, Standard.WAITING_FOR_REQUESTER)
NOT_DONE = (*WAITING, Standard.OPEN, *GOING_ON)


def _numbers(now):
    return {
        "waiting": Count("pk", filter=Q(status__standard__in=WAITING)),
        "open": Count("pk", filter=Q(status__standard=Standard.OPEN)),
        "in_progress": Count("pk", filter=Q(status__standard__in=GOING_ON)),
        "resolved": Count("pk", filter=Q(status__standard__in=(Standard.RESOLVED, Standard.CLOSED))),
        "older": Count("pk", filter=Q(status__standard__in=NOT_DONE, submitted_at__lt=now - OLD)),
    }


def by_type():
    """Counts and the name of the type, for the overview of the organization. Drafts are not counted, because nobody
    but whoever writes one knows of it."""
    locale, numbers = i18n.current_locale(), _numbers(timezone.now())
    sent = Request.objects.system("count for the overview").filter(submitted_at__isnull=False)
    found = {row.pop("type"): row for row in sent.order_by().values("type").annotate(**numbers)}
    types = RequestType.objects.exclude(state=RequestType.State.DRAFT).select_related("department", "item_type")
    rows = [
        {
            "type": {"id": type.id, "label": i18n.label(type.item_type.name_en, type.item_type.name_ar, locale)},
            "department": i18n.label(type.department.name_en, type.department.name_ar, locale),
            **found.get(type.id, dict.fromkeys(numbers, 0)),
        }
        for type in types
    ]
    return sorted(rows, key=lambda row: (row["department"].casefold(), row["type"]["label"].casefold()))


def by_department(user_id):
    """The same numbers of what the person reads as somebody who works there, with how many are late and the one that
    has waited longest."""
    locale, now = i18n.current_locale(), timezone.now()
    found = department_requests.of_readers(user_id, Request.objects.visible_to(user_id))
    current = Step.objects.visible_to(user_id).filter(state=Step.State.ACTIVE)
    clocks = Target.objects.visible_to(user_id)
    found = department_requests.with_wait(found, current, clocks, now)
    late = {"late": Count("pk", filter=Q(is_late=True, status__standard__in=NOT_DONE))}
    named = {"code": F("department__code"), "en": F("department__name_en"), "ar": F("department__name_ar")}
    rows = found.order_by().values("department", **named).annotate(**_numbers(now), **late)
    longest = {
        request.department_id: {"number": queues.number(request.issue), "since": request.since}
        for request in found.filter(status__standard__in=NOT_DONE)
        .select_related("issue__project")
        .order_by("department", "since", "pk")
        .distinct("department")
    }
    shown = [
        {
            "id": row.pop("department"),
            "code": row.pop("code"),
            "label": i18n.label(row.pop("en"), row.pop("ar"), locale),
            **row,
        }
        for row in rows
    ]
    return sorted(
        ({**row, "longest": longest.get(row["id"])} for row in shown), key=lambda row: row["label"].casefold()
    )
