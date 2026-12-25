# SPDX-License-Identifier: AGPL-3.0-only

"""A request on its way through the approval steps of the version it was sent with."""

from datetime import timedelta

from django.utils import timezone

from projectzero.items import values
from projectzero.req import conditions, events, hand_over, standins
from projectzero.req.models import Assignment, Status, Step
from projectzero.req.service.base import set_status

Standard = Status.Standard
State = Assignment.State
# How long a step waits for somebody who can decide before its department hears of it.
BLOCKED_NOTICE_AFTER = timedelta(days=1)


def start(request, actor):
    """Work out which steps the answers skip and who decides at every other one, and ask those of the first. Without
    steps it is open at once."""
    steps, version = [], request.type_version.definition
    given = values.read([request.pk])[request.pk]
    _, answers = conditions.asked(version["form"], given, conditions.of_requester(request.asker_id))
    for number, definition in enumerate(version["chain"]["steps"], 1):
        if reason := _why_skipped(version["chain"], definition, answers):
            # Nobody is asked, so nobody gets to read the request through it.
            _step(request, number, definition, state=Step.State.SKIPPED, skip_reason=reason)
            continue
        found = hand_over.approvers_for(definition, request)
        step = _step(request, number, definition, flagged_fallback=found.flagged)
        if found.flagged:
            step.rule = Step.Rule.ANY
            step.save()
        _assign(request, step, found.people, State.UPCOMING)
        steps.append(step)
    if not steps:
        return set_status(request, Standard.OPEN, actor)
    set_status(request, Standard.WAITING_FOR_APPROVAL, actor)
    start_step(request, steps[0], actor)


def _step(request, number, definition, **more):
    named = {"name_en": definition["name"]["en"], "name_ar": definition["name"]["ar"], "rule": definition["rule"]}
    step = Step(request=request, cycle=request.cycle, number=number, **named, **more)
    step.save(force_insert=True)
    return step


def _why_skipped(chain, step, answers):
    for row in (chain, step):
        if not conditions.holds(row.get("only_when"), answers):
            return conditions.why(row["only_when"], answers)
    return None


def start_step(request, step, actor):
    """Ask the people who were worked out when the request was sent, without those who cannot decide any more."""
    upcoming = Assignment.objects.of(request).filter(step=step, state=State.UPCOMING)
    known = dict(upcoming.values_list("approver_id", "sources"))
    definition = hand_over.definition(step, request)
    found = hand_over.approvers_for(definition, request, known)
    move(upcoming.exclude(approver__in=list(found.people)), State.REMOVED)
    move(upcoming, State.WAITING)
    _assign(request, step, {id: lines for id, lines in found.people.items() if id not in known}, State.WAITING)

    step.state, step.activated_at = Step.State.ACTIVE, timezone.now()
    hand_over.set_deadlines(step, request, definition["target"])
    if found.flagged:
        step.rule, step.flagged_fallback = Step.Rule.ANY, True
    step.blocked_notice_at = blocked_notice(found)
    step.save()
    request.blocked = found.blocked
    request.save(update_fields=["blocked", "updated_at"])
    events.emit("step_blocked" if found.blocked else "step_started", request, actor, step=step)
    standins.refresh(request)


def blocked_notice(found):
    return timezone.now() + BLOCKED_NOTICE_AFTER if found.blocked else None


def complete_step(request, step, actor):
    """Everyone who had to approve has done it. The next step begins, and after the last one the request is open."""
    step.state, step.completed_at = Step.State.COMPLETE, timezone.now()
    step.save()
    later = Step.objects.of(request).filter(cycle=request.cycle, state=Step.State.UPCOMING, number__gt=step.number)
    if following := later.order_by("number").first():
        start_step(request, following, actor)
    else:
        set_status(request, Standard.OPEN, actor)


def close_open_assignments(request, waiting, active):
    """Nobody is asked any more. What was waiting gets the state `waiting`, and its step the state `active`."""
    assignments, steps = Assignment.objects.of(request), Step.objects.of(request)
    move(assignments.filter(state=State.WAITING), waiting)
    move(assignments.filter(state=State.UPCOMING), State.CANCELLED)
    steps.filter(state=Step.State.ACTIVE).update(state=active, completed_at=timezone.now(), updated_at=timezone.now())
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
