# SPDX-License-Identifier: AGPL-3.0-only

from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from projectzero.core import jobs
from projectzero.org import deactivation, people
from projectzero.req import events, hand_over, standins
from projectzero.req.content import files
from projectzero.req.models import Assignment, Request, Status, Step, Target
from projectzero.req.service import approval, lifecycle, targets
from plane.db.models import IssueAssignee

ENDED = (Status.Standard.RESOLVED, Status.Standard.CLOSED, Status.Standard.REJECTED, Status.Standard.CANCELLED)


@jobs.handler("req.close_resolved", merge=lambda queued, new: new)
@transaction.atomic
def close_resolved(payload):
    """Nothing to do if its requester has answered."""
    requests = Request.objects.system("close a resolved request after the waiting time").select_for_update(of=("self",))
    request = requests.filter(pk=payload["request"]).first()
    if request is None or request.status.standard != Status.Standard.RESOLVED:
        return
    if request.resolved_at.isoformat() != payload["resolved_at"]:
        return
    if timezone.now() < lifecycle.closes_at(request):
        # It was reopened and resolved again while this job was waiting, and the job kept its time. Or its department
        # has new holidays.
        lifecycle.close_later(request)
    else:
        lifecycle.close(request)


def _locked(request_id):
    # Every change, including a human decision, locks the request before reading its steps and clocks.
    requests = Request.objects.system("check what is waiting").select_for_update(of=("self",))
    return requests.filter(pk=request_id).first()


def _locked_step(request_id, step_id):
    if request := _locked(request_id):
        step = Step.objects.of(request).filter(pk=step_id, cycle=request.cycle, state=Step.State.ACTIVE).first()
        if step:
            step.request = request
            return step


@shared_task
def queue_unused_files():
    jobs.enqueue("req.unused_files", {}, dedupe_key="req.unused_files")


@jobs.handler("req.unused_files")
def delete_unused_files(payload=None):
    """Sent for a comment or an answer that never came. Plane would forget its row and leave it in the storage, where
    nothing finds it any more, not even when the request is deleted for good."""
    before = timezone.now() - timedelta(days=1)
    requests = Request.objects.system("delete files that nobody used").filter(pk__in=files.with_unused(before))
    for request_id in list(requests.values_list("pk", flat=True)):
        with transaction.atomic():
            if request := _locked(request_id):
                files.delete(files.unused(request, before))


@shared_task
def queue_step_targets():
    jobs.enqueue("req.step_targets", {}, dedupe_key="req.step_targets")


@jobs.handler("req.step_targets")
def check_step_targets(payload=None):
    now = timezone.now()
    due = Q(reminded_at=None, remind_at__lte=now) | Q(late_notified_at=None, escalate_at__lte=now)
    steps = Step.objects.system("send approval reminders and check late steps").filter(due, state=Step.State.ACTIVE)
    for request_id, step_id in steps.values_list("request_id", "pk").iterator():
        with transaction.atomic():
            if step := _locked_step(request_id, step_id):
                hand_over.check_target(step, now)
    due = Q(warned_at=None, warn_at__lte=now) | Q(due_at__lt=now)
    clocks = Target.objects.system("say that a time target is near or missed")
    clocks = clocks.filter(due, completed_at=None, breached_at=None)
    for request_id in set(clocks.values_list("request_id", flat=True)):
        with transaction.atomic():
            if request := _locked(request_id):
                targets.check(request, now)
    blocked = Step.objects.system("ask again where nobody could decide")
    blocked = blocked.filter(state=Step.State.ACTIVE, request__blocked=True)
    for request_id, step_id in blocked.values_list("request_id", "pk"):
        with transaction.atomic():
            if (step := _locked_step(request_id, step_id)) and step.request.blocked:
                _try_again(step, now)
    # A leave begins and ends without anybody doing anything.
    standins.refresh_all()


def _try_again(step, now):
    """Nobody could decide at the step. Somebody may now, or else its department hears of it once."""
    request = step.request
    found = hand_over.approvers_for(hand_over.definition(step, request), request)
    if not found.blocked:
        _ask(request, step, found)
    elif step.blocked_notice_at and step.blocked_notice_at <= now:
        step.blocked_notice_at = None
        step.save(update_fields=["blocked_notice_at", "updated_at"])
        events.emit("still_blocked", request, step=step)


def _ask(request, step, found):
    """Those who were found decide at the step from now on, or nobody can yet."""
    rows = Assignment.objects.of(request).filter(step=step)
    for id, sources in found.people.items():
        rows.update_or_create(
            request=request,
            step=step,
            approver_id=id,
            defaults={"sources": sources, "state": Assignment.State.WAITING},
        )
    if found.flagged or found.blocked:
        step.flagged_fallback, step.rule = True, Step.Rule.ANY
    step.blocked_notice_at = approval.blocked_notice(found)
    step.save(update_fields=["flagged_fallback", "rule", "blocked_notice_at", "updated_at"])
    request.blocked = found.blocked
    request.save(update_fields=["blocked", "updated_at"])
    events.emit("step_blocked" if found.blocked else "step_started", request, step=step)


@deactivation.register_counter
def depends_on(user_id):
    """The requests a person works on, and the approvals that wait for them."""
    theirs = IssueAssignee.objects.filter(assignee_id=user_id).values("issue_id")
    requests = Request.objects.system("count what depends on somebody who leaves").filter(pk__in=theirs)
    return {
        "open_requests": requests.exclude(status__standard__in=ENDED).count(),
        "pending_approvals": Assignment.objects.asked(user_id).filter(state=Assignment.State.WAITING).count(),
    }


@deactivation.register_follow_up
def replace_departed(user_id):
    """A waiting approver has left. Re-running the follow-up sees only assignments still waiting."""
    waiting = Assignment.objects.asked(user_id).filter(state=Assignment.State.WAITING)
    for request_id, step_id in waiting.values_list("request_id", "step_id"):
        with transaction.atomic():
            step = _locked_step(request_id, step_id)
            if not step or people.active().filter(id=user_id).exists():
                continue
            request = step.request
            removed = waiting.filter(step=step).update(state=Assignment.State.REMOVED, updated_at=timezone.now())
            rows = Assignment.objects.of(request).filter(step=step)
            if not removed or rows.filter(state=Assignment.State.WAITING).exists():
                continue
            if rows.filter(state=Assignment.State.DECIDED).exists():
                approval.complete_step(request, step, None)
                continue
            _ask(request, step, hand_over.approvers_for(hand_over.definition(step, request), request, {}))
    # Including the steps where they stood in for somebody.
    standins.refresh_all()
