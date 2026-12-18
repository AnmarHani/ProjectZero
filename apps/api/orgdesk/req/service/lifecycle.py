# SPDX-License-Identifier: AGPL-3.0-only

"""From Open to Closed: somebody takes the request, works on it and resolves it, and its requester confirms or reopens
it. Nobody has an open request. Whoever takes or gets it, has it until it is handed back."""

from contextlib import contextmanager, nullcontext
from datetime import timedelta

from orgdesk.core import audit, jobs
from orgdesk.core.errors import Conflict, Refused
from orgdesk.core.permissions import DEPT_REQUESTS_ASSIGN, TYPE
from orgdesk.org import access, changes, people
from orgdesk.req import events, queues, types
from orgdesk.req.content import assignee, issue
from orgdesk.req.models import Request, Status
from orgdesk.req.service.base import locked, set_status
from orgdesk.req.service.drafts import is_theirs

Standard = Status.Standard

IN_WORK = (Standard.OPEN, Standard.IN_PROGRESS, Standard.WAITING_FOR_REQUESTER)
# Between these a person changes the status by hand. All others follow from what people decide.
WORKING = (*IN_WORK, Standard.RESOLVED)

# FR-13.7 asks for 5 working days. They are counted once there is a working calendar (TK-199).
CLOSE_AFTER = timedelta(days=7)

# Before and after: who had the request, and its status.
STATE = ("resolver", "status")
audit.register_action("request.taken", "request", keys=STATE)
audit.register_action("request.assigned", "request", keys=STATE)
audit.register_action("request.resolved", "request", keys=STATE)
audit.register_action("request.reopened", "request", keys=STATE)
audit.register_action("request.closed", "request", keys=STATE)


def take(user, request_id):
    with locked(request_id, user.id) as request:
        if user.id not in types.resolvers(request.type):
            raise Refused()
        holder = assignee.of(request)
        if holder and request.status.standard in IN_WORK:
            if holder == user:  # They pressed twice.
                return request
            raise _conflict("already_taken", by=holder.display_name)
        if request.status.standard != Standard.OPEN:
            raise _conflict("not_open")
        with _recorded("request.taken", request, user):
            assignee.set(request, user, user)
            set_status(request, Standard.IN_PROGRESS, user)
        events.emit("taken", request, user)
    return request


def release(user, request_id):
    with locked(request_id, user.id) as request:
        if not has(request, user.id):
            raise _conflict("not_yours")
        _hand_over(request, None, user)
    return request


def assign(user, request_id, resolver):
    """By the ID of a resolver of the type. None puts the request back into the queue."""
    with locked(request_id, user.id) as request:
        _check_manages(request, user)
        person = None
        if resolver:
            person = people.active().filter(id__in=types.resolvers(request.type) & {resolver}).first()
            if person is None:
                raise _conflict("not_a_resolver")
        _hand_over(request, person, user)
    return request


def set_priority(user, request_id, priority):
    with locked(request_id, user.id) as request:
        _check_manages(request, user)
        _check_in_work(request)
        before = request.issue.priority
        if priority != before:
            issue.set_priority(request, priority, user)
            events.emit("priority_changed", request, user, before=before)
    return request


def transition(user, request_id, status):
    """By hand, to one of `WORKING`."""
    with locked(request_id, user.id) as request:
        if not may_work(request, user.id):
            raise Refused()
        move(request, status, user)
    return request


def resolve(user, request_id):
    return transition(user, request_id, Standard.RESOLVED)


def confirm(user, request_id):
    with _answered(user, request_id) as request:
        close(request, user)
    return request


def reopen(user, request_id):
    """Whoever had it has it again, if they still resolve such requests."""
    with _answered(user, request_id) as request:
        holder = assignee.of(request)
        stays = holder and holder.id in types.resolvers(request.type)
        _go_on(request, Standard.IN_PROGRESS if stays else Standard.OPEN, user, "reopened")
    return request


# What follows is for a request that is `locked` already.


def manages(request, user_id):
    return access.can(user_id, DEPT_REQUESTS_ASSIGN, {TYPE: request.type_id})


def has(request, user_id):
    """It was given to them, and they still resolve requests of its type."""
    holder = assignee.of(request)
    return holder is not None and holder.id == user_id and user_id in types.resolvers(request.type)


@changes.before_commit
def _release_lost(ch):
    """Whoever no longer holds `dept.requests.resolve` on a type leaves its requests that they have, which go back to
    Open, however they lost it: a grant was revoked, they left a team, the type was moved (design 7.2)."""
    if not ch.affected_users:
        return
    rows = Request.objects.system("release what its resolver may no longer resolve").select_for_update(of=("self",))
    for request in rows.filter(assignee.taken(assignee__in=ch.affected_users), status__standard__in=IN_WORK):
        holder = assignee.of(request)
        if holder and holder.id not in types.resolvers(request.type):
            _hand_over(request, None, None)


def may_work(request, user_id):
    return manages(request, user_id) or has(request, user_id)


def move(request, status, actor=None):
    """To one of `WORKING` from one of them. Without an actor the system does it."""
    before = request.status.standard
    if not {before, status} <= set(WORKING):
        raise _conflict("not_a_working_status")
    if status == before:
        return
    if status != Standard.RESOLVED:
        _go_on(request, status, actor, "status_changed")
        return
    with _recorded("request.resolved", request, actor):
        set_status(request, status, actor)
    close_later(request)
    events.emit("resolved", request, actor)


def close(request, actor=None):
    with _recorded("request.closed", request, actor):
        set_status(request, Standard.CLOSED, actor)
    events.emit("closed", request, actor)


def close_later(request):
    """It closes by itself, if its requester does not answer."""
    jobs.enqueue(
        "req.close_resolved",
        {"request": str(request.pk), "resolved_at": request.resolved_at.isoformat()},
        run_at=request.resolved_at + CLOSE_AFTER,
        dedupe_key=f"close:{request.pk}",
    )


def _hand_over(request, person, actor):
    _check_in_work(request)
    before, previous = request.status.standard, assignee.of(request)
    status = before if person else Standard.OPEN
    if person and before == Standard.OPEN:
        status = Standard.IN_PROGRESS
    if (person, status) == (previous, before):
        return
    with _recorded("request.assigned", request, actor):
        assignee.set(request, person, actor)
        if status != before:
            set_status(request, status, actor)
    if person:
        events.emit("assigned", request, actor, resolver=person, previous=previous)
    else:
        events.emit("released", request, actor, previous=previous)


def _go_on(request, status, actor, event):
    """There is something to do again, or still."""
    before, previous = request.status.standard, assignee.of(request)
    if before == Standard.RESOLVED:
        entry = _recorded("request.reopened", request, actor)
    elif status == Standard.OPEN and previous:
        entry = _recorded("request.assigned", request, actor)
    else:
        entry = nullcontext()
    with entry:
        request.resolved_at = None
        if status == Standard.OPEN:
            assignee.set(request, None, actor)
        set_status(request, status, actor)
    events.emit(event, request, actor, before=before, previous=previous)


@contextmanager
def _answered(user, request_id):
    """A resolved request, for the answer of whoever asked for it."""
    with locked(request_id, user.id) as request:
        if not is_theirs(request, user.id):
            raise Refused()
        if request.status.standard != Standard.RESOLVED:
            raise _conflict("not_resolved")
        yield request


@contextmanager
def _recorded(action, request, actor):
    def state():
        holder = assignee.of(request)
        return {"resolver": holder and holder.id, "status": request.status.standard}

    before = state()
    yield
    audit.record(
        action,
        actor=actor,
        target_id=request.pk,
        target_ref=queues.number(request.issue),
        department_id=request.department_id,
        private=True,
        before=before,
        after=state(),
    )


def _check_manages(request, user):
    if not manages(request, user.id):
        raise Refused()


def _check_in_work(request):
    if request.status.standard not in IN_WORK:
        raise _conflict("not_open")


def _conflict(code, **details):
    return Conflict(code, details, message_key=f"lifecycle.{code}")
