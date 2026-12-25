# SPDX-License-Identifier: AGPL-3.0-only

from contextlib import contextmanager

from django.db import transaction
from django.utils import timezone

from projectzero.core.errors import NotFound
from projectzero.req import events, queues
from projectzero.req.content import issue
from projectzero.req.models import Request, Status
from projectzero.req.service import targets

Standard = Status.Standard

# Status -> the column that keeps when the request first got there.
TIMES = {Standard.OPEN: "opened_at", Standard.RESOLVED: "resolved_at", Standard.CLOSED: "closed_at"}
# Status -> the event of getting there for the first time.
EVENTS = {Standard.OPEN: "opened", Standard.CANCELLED: "cancelled"}


@contextmanager
def locked(request_id, user_id):
    """The request, for a change. Others who change the same request wait until this one is saved."""
    with transaction.atomic():
        # Nothing is joined to it here: after waiting, the other rows would still be those from before.
        rows = Request.objects.visible_to(user_id).select_for_update(of=("self",))
        request = rows.filter(pk=request_id).first()
        if request is None:
            raise NotFound()
        yield request


def set_status(request, standard, actor, own=None):
    """The one place where a request gets another status, in our table, in Plane's and in its history. `own` is one of
    the department's that means `standard`. Between two that mean the same only the name is new."""
    before = request.status.standard
    request.status = own or queues.status(request.department_id, standard)
    column = TIMES.get(standard)
    is_first = column is None or getattr(request, column) is None
    if column and is_first:
        setattr(request, column, timezone.now())
    request.save()
    if before != standard:
        targets.transition(request, before, standard, is_first)
    issue.set_state(request)
    issue.log(request, actor, "status", before, str(standard), new_id=request.status_id)
    if is_first and standard in EVENTS:
        events.emit(EVENTS[standard], request, actor)
