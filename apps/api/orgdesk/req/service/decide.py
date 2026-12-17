# SPDX-License-Identifier: AGPL-3.0-only

"""What an approver decides about a request, and how its requester sends it again after it was sent back."""

from orgdesk.core import audit
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.req import events, queues
from orgdesk.req.models import Assignment, Decision, Status, Step
from orgdesk.req.service import approval
from orgdesk.req.service.base import locked, set_status
from orgdesk.req.service.drafts import is_sent_back, is_theirs
from orgdesk.req.service.submit import check_answers, record, sent_with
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
    theirs = Assignment.objects.asked(user.id).filter(pk=assignment_id)
    request_id = theirs.values_list("request", flat=True).first()
    if request_id is None:
        raise NotFound()
    try:
        with locked(request_id, user.id) as request:
            # Only now: somebody else may have decided while this waited for the lock.
            return _decide(request, user, theirs.select_related("step").get(), decision, comment.strip())
    except NotFound:
        # They were asked, so they know of it. But it was cancelled, and with that they cannot open it any more.
        raise _no_longer_asked() from None


def _decide(request, user, assignment, decision, comment):
    step = assignment.step
    if assignment.state != Asked.WAITING:
        raise _too_late(request, assignment)
    if is_theirs(request, user.id):
        # `approvers` never asks them. This is the second lock on that door (FR-12.10).
        raise Refused("own_request", message_key="approvals.own_request")
    if decision != Kind.APPROVE and not comment:
        raise Invalid("comment_required", message_key="approvals.comment_required")

    made = Decision(
        request_id=request.pk,
        step_id=step.id,
        assignment_id=assignment.id,
        decided_by=user.id,
        decision=decision,
        comment=comment,
    )
    made.save(force_insert=True)
    assignment.state = Asked.DECIDED
    assignment.save(update_fields=["state", "updated_at"])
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

    others = Assignment.objects.of(request).filter(step=step, state=Asked.WAITING)
    if step.rule == Step.Rule.ANY:
        approval.move(others, Asked.SUPERSEDED)
    events.emit("decided", request, user, decision=made, step=step)
    if not others.exists():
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
