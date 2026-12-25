# SPDX-License-Identifier: AGPL-3.0-only

"""Who decides for an approver who is on leave.

Only a step that waits has stand-ins, so nobody opens a request before somebody is asked to decide about it. When the
approver is back, or the stand-in leaves too, whoever has not decided loses it at that moment. Org admins are never
chosen here: one of them would otherwise get in by setting the leave of somebody else.
"""

from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Lower

from projectzero.org import changes, leave, people
from projectzero.org.access import managers
from projectzero.req import approvers, events
from projectzero.req.models import Assignment, Request

WAITING = Q(state=Assignment.State.WAITING)


def refresh(request, away=None):
    """For a request that is locked, whenever others are asked or others are away. `away` is from `leave.on_leave`."""
    away = leave.on_leave() if away is None else away
    rows = Assignment.objects.of(request).filter(WAITING, approver__isnull=False)
    for row in rows.select_related("step", "approver"):
        before, row.stand_in_id = row.stand_in_id, _choose(request, row.approver_id, away)
        if row.stand_in_id != before:
            row.save(update_fields=["stand_in", "updated_at"])
            events.emit("stand_in_changed", request, assignment=row, previous=before)


def refresh_all():
    """Every request that waits for somebody who is away, or has a stand-in who may not be needed any more."""
    away = leave.on_leave()
    rows = Assignment.objects.system("choose who decides for approvers on leave").filter(WAITING)
    waiting = rows.filter(Q(approver__in=list(away)) | Q(stand_in__isnull=False)).values_list("request_id", flat=True)
    for request_id in sorted(set(waiting)):
        with transaction.atomic():
            found = Request.objects.system("lock a request to choose a stand-in").select_for_update(of=("self",))
            if request := found.filter(pk=request_id).first():
                refresh(request, away)


def _choose(request, approver_id, away):
    if approver_id not in away:
        return None
    chosen = leave.decides_for(approver_id, away)
    asked_for_it = approvers.of_the_request(request)
    may = people.active().filter(id__in=chosen).exclude(id__in=asked_for_it).values_list("id", flat=True)
    if first := next((id for id in chosen if id in set(may)), None):
        return first
    others = managers.department_managers(request.department_id) - {approver_id, *away.keys(), *asked_for_it}
    return (
        people.active().filter(id__in=others).order_by(Lower("display_name"), "id").values_list("id", flat=True).first()
    )


@changes.before_commit
def _after_a_change(ch):
    """Their leave, their manager or who manages the department may be another one."""
    if ch.affected_users:
        refresh_all()
