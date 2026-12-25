# SPDX-License-Identifier: AGPL-3.0-only

"""What an approver decides about a request, and how its requester sends it again after it was sent back."""

from django.db.models import Q

from projectzero.core import audit
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.req import approvers, events, hand_over, queues
from projectzero.req.models import Assignment, Decision, Status, Step
from projectzero.req.service import approval
from projectzero.req.service.base import locked, set_status
from projectzero.req.service.drafts import is_sent_back
from projectzero.req.service.submit import check_answers, record, sent_with
from plane.db.models import User

Kind = Decision.Kind
Asked = Assignment.State

# One of these is enough to end the approval -> what the request and its step are then.
ENDS = {
    Kind.REJECT: (Status.Standard.REJECTED, Step.State.REJECTED),
    Kind.SEND_BACK: (Status.Standard.CHANGES_REQUESTED, Step.State.SENT_BACK),
}

audit.register_action("request.decided", "request", keys=("decision_id", "step", "decision"))


def decide(user, assignment_id, decision, comment=""):
    """Returns the `Decision`. It is final."""
    theirs = Assignment.objects.turn_of(user.id).filter(pk=assignment_id)
    request_id = theirs.values_list("request", flat=True).first()
    if request_id is None:
        raise NotFound()
    try:
        with locked(request_id, user.id) as request:
            # Only now: somebody else may have decided while this waited for the lock, or a leave has ended.
            assignment = theirs.select_related("step").first()
            if assignment is None:
                raise _no_longer_asked()
            return _decide(request, user, assignment, decision, comment.strip())
    except NotFound:
        # They were asked, so they know of it. But it was cancelled, and with that they cannot open it any more.
        raise _no_longer_asked() from None


def _decide(request, user, assignment, decision, comment):
    step = assignment.step
    if assignment.state != Asked.WAITING:
        raise _too_late(request, assignment)
    if user.id in approvers.of_the_request(request):
        # `approvers` never asks them. This is the second lock on that door.
        raise Refused("own_request", message_key="approvals.own_request")
    if decision != Kind.APPROVE and not comment:
        raise Invalid("comment_required", message_key="approvals.comment_required")

    waiting = Assignment.objects.of(request).filter(step=step, state=Asked.WAITING)
    # One decision counts wherever they are asked in this step, for themselves and for others.
    mine = list(waiting.filter(Q(approver=user) | Q(stand_in=user)).order_by("id"))
    assignment = next((row for row in mine if row.approver_id == user.id), assignment)
    others = waiting.exclude(pk__in=[row.pk for row in mine])
    covers = any(hand_over.handed_to(row) for row in mine)
    counts_for = {row.approver_id for row in mine if row.pk != assignment.pk}
    if covers:
        counts_for |= set(others.values_list("approver_id", flat=True))
    made = Decision(
        request_id=request.pk,
        step_id=step.id,
        assignment_id=assignment.id,
        decided_by=user.id,
        on_behalf_of=None if assignment.approver_id == user.id else assignment.approver_id,
        decision=decision,
        comment=comment,
        also_counts_for=sorted(str(id) for id in counts_for - {None}),
    )
    made.save(force_insert=True)
    approval.move(Assignment.objects.of(request).filter(pk__in=[row.pk for row in mine]), Asked.DECIDED)
    audit.record(
        "request.decided",
        actor=user,
        target_id=request.pk,
        target_ref=queues.number(request.issue),
        department_id=request.department_id,
        private=True,
        after={"decision_id": made.id, "step": step.number, "decision": decision},
    )

    if decision in ENDS:
        standard, state = ENDS[decision]
        approval.close_open_assignments(request, Asked.SUPERSEDED, state)
        events.emit("decided", request, user, decision=made, step=step)
        set_status(request, standard, user)
        events.emit(str(standard), request, user, decision=made, step=step)
        return made

    # Hand-over offers an extra way to decide. It must never add a requirement under "all".
    complete = covers or step.rule == Step.Rule.ANY or not any(not hand_over.handed_to(row) for row in others)
    if complete:
        approval.move(others, Asked.SUPERSEDED)
    events.emit("decided", request, user, decision=made, step=step)
    if complete:
        approval.complete_step(request, step, user)
    return made


def resubmit(user, request_id, key=None):
    """Send it again after the changes, by the form and the steps of the version it was first sent with. Everybody is
    asked again. `key` is as in `submit`."""
    with locked(request_id, user.id) as request:
        if not is_sent_back(request, user.id):
            if first := sent_with(user, key):
                return first
            raise Conflict("not_sent_back", message_key="approvals.not_sent_back")
        check_answers(request, request.type_version.definition)
        request.cycle += 1
        request.idempotency_key = key
        request.save()
        record("request.submitted", request, user)
        events.emit("submitted", request, user)
        approval.start(request, user)
    return request


def _too_late(request, assignment):
    if assignment.state not in (Asked.DECIDED, Asked.SUPERSEDED):
        return _no_longer_asked()
    made = Decision.objects.of(request).filter(step_id=assignment.step_id).order_by("-decided_at")
    last = made.filter(assignment_id=assignment.id).first() or made.first()
    by = User.objects.filter(id=last.decided_by).values("id", "display_name").first()
    return Conflict("already_decided", {"by": by, "at": last.decided_at}, message_key="approvals.already_decided")


def _no_longer_asked():
    return Conflict("no_longer_asked", message_key="approvals.no_longer_asked")
