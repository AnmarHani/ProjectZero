# SPDX-License-Identifier: AGPL-3.0-only

"""Where a request is on its way: sent, each approval step, the work of the department, done (FR-12.4, FR-13.2)."""

from collections import defaultdict

from django.db.models import F, Prefetch
from django.db.models.functions import Lower

from orgdesk.core import i18n
from orgdesk.req import chain, detail, readers, rows, types
from orgdesk.req.models import Assignment, Decision, Status, Step
from plane.db.models import User

Standard = Status.Standard
Asked = Assignment.State

STATES = {
    Step.State.UPCOMING: "not_started",
    Step.State.ACTIVE: "current",
    Step.State.COMPLETE: "finished",
    Step.State.CANCELLED: "not_started",
}
WORK = {
    Standard.OPEN: "current",
    Standard.IN_PROGRESS: "current",
    Standard.WAITING_FOR_REQUESTER: "current",
    Standard.RESOLVED: "finished",
    Standard.CLOSED: "finished",
}
DONE = {Standard.RESOLVED: "current", Standard.CLOSED: "finished"}


def steps_of(*requests):
    """`{request.pk: its steps}` since it was last sent, in order. Each has its `assignments` by name."""
    by_name = (
        Assignment.objects.of(*requests).select_related("approver").order_by(Lower("approver__display_name"), "id")
    )
    steps = Step.objects.of(*requests).filter(cycle=F("request__cycle")).order_by("number")
    found = {request.pk: [] for request in requests}
    for step in steps.prefetch_related(Prefetch("assignments", by_name)):
        found[step.request_id].append(step)
    return found


def shown(request, steps):
    """These steps of the request as the web draws them, with everyone who was worked out by name."""
    made = list(Decision.objects.of(request).order_by("decided_at"))
    people = User.objects.in_bulk({decision.decided_by for decision in made})
    locale, decisions = i18n.current_locale(), defaultdict(list)
    for each in made:
        told = {"by": rows.person(people.get(each.decided_by)), "for": None}
        told |= {"decision": each.decision, "comment": each.comment, "at": each.decided_at}
        decisions[each.step_id].append(told)
    return [_step(step, decisions[step.id], locale) for step in steps]


def current(steps):
    """The step that waits for a decision, if there is one."""
    return next((step for step in steps if step.state == Step.State.ACTIVE), None)


def waiting_for(step):
    return [rows.person(one.approver) for one in step.assignments.all() if one.state == Asked.WAITING]


def _step(step, decisions, locale):
    asked = [one for one in step.assignments.all() if one.approver]
    return {
        "number": step.number,
        "name": i18n.name(step.name_en, step.name_ar, locale),
        "rule": step.rule,
        "state": STATES.get(step.state, step.state),
        "skip_reason": step.skip_reason,
        "flagged": step.flagged_fallback,
        "since": step.activated_at,
        "approvers": [{**rows.person(one.approver), "state": one.state} for one in asked],
        "decisions": decisions,
        "progress": {
            "approved": len([one for one in decisions if one["decision"] == Decision.Kind.APPROVE]),
            "of": _needed(step, asked),
        },
    }


def _needed(step, asked):
    """How many approvals complete it."""
    return 1 if step.rule == Step.Rule.ANY else len([one for one in asked if one.state != Asked.REMOVED])


@rows.register_od
def _in_lists(requests, user_id):
    """The status of a request that waits for approval says at which step, and for whom."""
    waiting = [request for request in requests if request.status.standard == Standard.WAITING_FOR_APPROVAL]
    if not waiting:
        return {}
    locale, steps, found = i18n.current_locale(), steps_of(*waiting), {}
    for request in waiting:
        step, status = current(steps[request.pk]), request.status
        if step is None:
            continue
        name = i18n.label(step.name_en, step.name_ar, locale)
        at = {"number": step.number, "of": len(steps[request.pk]), "name": name}
        found[request.pk] = {
            "step": at,
            "waiting_for": waiting_for(step),
            "status": {
                "standard": status.standard,
                "label": i18n.label(status.name_en, status.name_ar, locale),
                "phrase": i18n.t("approvals.blocked" if request.blocked else "approvals.waiting", locale, **at),
            },
        }
    return found


@detail.register_od
def _on_its_page(requests, user_id):
    sent = [request for request in requests if request.submitted_at]
    return {request.pk: {"route": _route(request, steps_of(request)[request.pk])} for request in sent}


def _route(request, steps):
    standard = request.status.standard
    by = rows.person(request.submitted_by)
    return [
        {"kind": "submitted", "state": "finished", "at": request.submitted_at, "by": by},
        *({"kind": "step", **step} for step in shown(request, steps)),
        {"kind": "work", "state": WORK.get(standard, "not_started")},
        {"kind": "done", "state": DONE.get(standard, "not_started")},
    ]


def _before_sending(type):
    steps = chain.as_written(types.definition(type)["chain"]["steps"], type.department)
    once = {(one["label"], one["count"]): one for step in steps for one in step["approvers"]}
    return list(once.values())


def _worked_out(request):
    """Whom the steps ask, were asked in an earlier round, or will ask. Not the steps of the type as it is now."""
    asked = Assignment.objects.of(request).exclude(state__in=(Asked.REMOVED, Asked.CANCELLED))
    return readers.by_name(asked.values("approver"))


readers.register("approvers", _before_sending, of_sent=_worked_out)
