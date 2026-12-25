# SPDX-License-Identifier: AGPL-3.0-only

"""From Open to Closed. Resolvers may work together. The requester confirms the result or reopens it."""

from contextlib import contextmanager, nullcontext

from projectzero.core import audit, jobs
from projectzero.core.calendar import add_working_days, calendars_of
from projectzero.core.errors import Conflict, Refused
from projectzero.core.permissions import DEPT_REQUESTS_ASSIGN, TYPE
from projectzero.items import team_work
from projectzero.org import access, changes, people
from projectzero.req import events, queues, types
from projectzero.req.content import assignee, issue
from projectzero.req.models import Request, Status
from projectzero.req.service import targets
from projectzero.req.service.base import locked, set_status
from projectzero.req.service.drafts import is_theirs

Standard = Status.Standard

IN_WORK = (Standard.OPEN, Standard.IN_PROGRESS, Standard.WAITING_FOR_REQUESTER)
# Between these a person changes the status by hand. All others follow from what people decide.
WORKING = (*IN_WORK, Standard.RESOLVED)

# A resolved request closes by itself after this many working days of its department.
CLOSE_AFTER_DAYS = 5

# Before and after: who had the request, and its status.
STATE = ("resolver", "status")
audit.register_action("request.taken", "request", keys=STATE)
audit.register_action("request.assigned", "request", keys=STATE)
audit.register_action("request.resolved", "request", keys=STATE)
audit.register_action("request.reopened", "request", keys=STATE)
audit.register_action("request.closed", "request", keys=STATE)


def take(user, request_id):
    with locked(request_id, user.id) as request:
        if user.id not in types.resolvers(request.type) or not team_work.may_take(user.id, request.pk):
            raise Refused()
        holders = assignee.all_of(request)
        if holders and request.status.standard in IN_WORK:
            if user in holders:  # They pressed twice.
                return request
            holder = holders[0]
            if team_work.for_issue(request.pk):
                by = {"id": holder.id, "display_name": holder.display_name}
                raise Conflict("already_taken", {"by": by}, message_key="team_work.already_taken")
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
        _remove(request, [user], user)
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
            targets.priority_changed(request)
            events.emit("priority_changed", request, user, before=before)
    return request


def transition(user, request_id, status, id=None):
    """By hand, to one of `WORKING`, or to the department's own status with this ID that means the same."""
    with locked(request_id, user.id) as request:
        if not may_work(request, user.id):
            raise Refused()
        own = id and Status.objects.filter(pk=id, department=request.department_id, standard=status).first()
        if id and not own:
            raise _conflict("status_gone")
        move(request, status, user, own)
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
        _go_on(request, Standard.IN_PROGRESS, user, "reopened")
    return request


# What follows is for a request that is `locked` already.


def manages(request, user_id):
    return access.can(user_id, DEPT_REQUESTS_ASSIGN, {TYPE: request.type_id})


def has(request, user_id):
    """It was given to them, and they still resolve requests of its type."""
    return any(person.id == user_id for person in assignee.all_of(request)) and user_id in types.resolvers(request.type)


@changes.before_commit
def _release_lost(ch):
    """Drop only the resolvers who lost access, returning a request to Open when the last one leaves."""
    if not ch.affected_users:
        return
    rows = Request.objects.system("release what its resolver may no longer resolve").select_for_update(of=("self",))
    for request in rows.filter(assignee.taken(assignee__in=ch.affected_users), status__standard__in=IN_WORK):
        eligible = types.resolvers(request.type)
        lost = [person for person in assignee.all_of(request) if person.id not in eligible]
        if lost:
            _remove(request, lost, None)


def _remove(request, lost, actor):
    _check_in_work(request)
    keep = [person for person in assignee.all_of(request) if person not in lost]
    if not keep:
        _hand_over(request, None, actor)
        return
    with _recorded("request.assigned", request, actor):
        assignee.replace(request, keep, actor)
    for person in lost:
        events.emit("released", request, actor, previous=person)


def may_work(request, user_id):
    return manages(request, user_id) or has(request, user_id)


def move(request, status, actor=None, own=None):
    """To one of `WORKING` from one of them. Without an actor the system does it."""
    before = request.status.standard
    if not {before, status} <= set(WORKING):
        raise _conflict("not_a_working_status")
    if status == before:
        if own and own != request.status:
            set_status(request, status, actor, own)
            events.emit("status_renamed", request, actor)
        return
    if status != Standard.RESOLVED:
        _go_on(request, status, actor, "status_changed", own)
        return
    with _recorded("request.resolved", request, actor):
        set_status(request, status, actor, own)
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
        run_at=closes_at(request),
        dedupe_key=f"close:{request.pk}",
    )


def closes_at(request):
    id = request.department.calendar_id
    return add_working_days(request.resolved_at, CLOSE_AFTER_DAYS, calendars_of([id])[id])


def _hand_over(request, person, actor):
    _check_in_work(request)
    before, holders = request.status.standard, assignee.all_of(request)
    previous = next(iter(holders), None)
    status = before if person else Standard.OPEN
    if person and before == Standard.OPEN:
        status = Standard.IN_PROGRESS
    if (person, status) == (previous, before) and len(holders) <= 1:
        return
    with _recorded("request.assigned", request, actor):
        assignee.set(request, person, actor)
        if status != before:
            set_status(request, status, actor)
            events.emit("assignment_status_changed", request, actor, before=before)
    for other in holders[1:]:
        if other != person:
            events.emit("released", request, actor, previous=other)
    if person:
        events.emit("assigned", request, actor, resolver=person, previous=previous)
    else:
        events.emit("released", request, actor, previous=previous)


def _go_on(request, status, actor, event, own=None):
    """There is something to do again, or still."""
    before, holders = request.status.standard, assignee.all_of(request)
    previous = next(iter(holders), None)
    remaining = holders
    if before == Standard.RESOLVED:
        eligible = types.resolvers(request.type)
        remaining = [person for person in holders if person.id in eligible]
        if event == "reopened" and not remaining:
            status = Standard.OPEN
        entry = _recorded("request.reopened", request, actor)
    elif status == Standard.OPEN and previous:
        entry = _recorded("request.assigned", request, actor)
    else:
        entry = nullcontext()
    with entry:
        request.resolved_at = None
        if status == Standard.OPEN:
            remaining = []
        if remaining != holders:
            assignee.replace(request, remaining, actor)
        set_status(request, status, actor, own)
    for other in holders[1:]:
        if other not in remaining:
            events.emit("released", request, actor, previous=other)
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
        ids = [person.id for person in assignee.all_of(request)]
        return {"resolver": ids if len(ids) > 1 else next(iter(ids), None), "status": request.status.standard}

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
