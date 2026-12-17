# SPDX-License-Identifier: AGPL-3.0-only

"""A request on its way through the approval steps of the version it was sent with."""

from django.utils import timezone

from orgdesk.req import approvers, events
from orgdesk.req.models import Assignment, Status, Step
from orgdesk.req.service.base import set_status

Standard = Status.Standard
State = Assignment.State


def start(request, actor):
    """Work out who decides at every step and ask those of the first one. Without steps it is open at once."""
    steps = []
    for number, definition in enumerate(request.type_version.definition["chain"]["steps"], 1):
        found = approvers.resolve(definition, request)
        step = Step(
            request=request,
            cycle=request.cycle,
            number=number,
            name_en=definition["name"]["en"],
            name_ar=definition["name"]["ar"],
            rule=Step.Rule.ANY if found.flagged else definition["rule"],
            flagged_fallback=found.flagged,
        )
        step.save(force_insert=True)
        _assign(request, step, found.people, State.UPCOMING)
        steps.append(step)
    if not steps:
        return set_status(request, Standard.OPEN, actor)
    set_status(request, Standard.WAITING_FOR_APPROVAL, actor)
    start_step(request, steps[0], actor)


def start_step(request, step, actor):
    """Ask the people who were worked out when the request was sent, without those who cannot decide any more."""
    upcoming = Assignment.objects.of(request).filter(step=step, state=State.UPCOMING)
    known = dict(upcoming.values_list("approver_id", "sources"))
    found = approvers.settle([(id, line) for id, lines in known.items() for line in lines], request)
    move(upcoming.exclude(approver__in=list(found.people)), State.REMOVED)
    move(upcoming, State.WAITING)
    _assign(request, step, {id: lines for id, lines in found.people.items() if id not in known}, State.WAITING)

    step.state, step.activated_at = Step.State.ACTIVE, timezone.now()
    if found.flagged:
        step.rule, step.flagged_fallback = Step.Rule.ANY, True
    step.save()
    request.blocked = found.blocked
    request.save(update_fields=["blocked", "updated_at"])
    events.emit("step_blocked" if found.blocked else "step_started", request, actor, step=step)


def complete_step(request, step, actor):
    """Everyone who had to approve has done it. The next step begins, and after the last one the request is open."""
    step.state, step.completed_at = Step.State.COMPLETE, timezone.now()
    step.save()
    later = Step.objects.of(request).filter(cycle=request.cycle, number__gt=step.number)
    if following := later.order_by("number").first():
        start_step(request, following, actor)
    else:
        set_status(request, Standard.OPEN, actor)


def close_open_assignments(request, waiting, active):
    """Nobody is asked any more. What was waiting gets the state `waiting`, and its step the state `active`."""
    assignments, steps = Assignment.objects.of(request), Step.objects.of(request)
    move(assignments.filter(state=State.WAITING), waiting)
    move(assignments.filter(state=State.UPCOMING), State.CANCELLED)
    move(steps.filter(state=Step.State.ACTIVE), active)
    move(steps.filter(state=Step.State.UPCOMING), Step.State.CANCELLED)
    request.blocked = False
    request.save(update_fields=["blocked", "updated_at"])


@events.on("cancelled")
def _after_cancelling(request, actor, **data):
    close_open_assignments(request, State.CANCELLED, Step.State.CANCELLED)


def move(rows, state):
    """Assignments or steps."""
    rows.update(state=state, updated_at=timezone.now())


def _assign(request, step, people, state):
    Assignment.objects.of(request).bulk_create(
        Assignment(request=request, step=step, approver_id=id, sources=lines, state=state)
        for id, lines in people.items()
    )
