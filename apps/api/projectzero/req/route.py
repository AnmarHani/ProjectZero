# SPDX-License-Identifier: AGPL-3.0-only

"""Where a request is on its way: sent, each approval step, the work of the department, done."""

from collections import defaultdict
from uuid import UUID

from django.db.models import F, Prefetch
from django.db.models.functions import Lower

from projectzero.core import i18n
from projectzero.req import chain, detail, hand_over, readers, rows, skipped, types
from projectzero.req.models import Assignment, Decision, Status, Step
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
        Assignment.objects.of(*requests)
        .select_related("approver", "stand_in")
        .order_by(Lower("approver__display_name"), "id")
    )
    steps = (
        Step.objects.of(*requests)
        .filter(cycle=F("request__cycle"))
        .select_related("request__type_version", "request__department")
        .order_by("number")
    )
    found = {request.pk: [] for request in requests}
    for step in steps.prefetch_related(Prefetch("assignments", by_name)):
        found[step.request_id].append(step)
    return found


def shown(request, steps, user_id):
    """These steps of the request as the web draws them for a person, with everyone who was worked out by name."""
    made = list(Decision.objects.of(request).order_by("decided_at"))
    named = {id for each in made for id in (each.decided_by, each.on_behalf_of, *map(UUID, each.also_counts_for)) if id}
    people = User.objects.in_bulk(named)
    locale, decisions = i18n.current_locale(), defaultdict(list)
    for each in made:
        told = {"by": rows.person(people.get(each.decided_by)), "for": rows.person(people.get(each.on_behalf_of))}
        told |= {"decision": each.decision, "comment": each.comment, "at": each.decided_at}
        if each.also_counts_for:
            also = (people.get(UUID(id)) for id in each.also_counts_for)
            told["also_counts_for"] = [rows.person(one) for one in also if one]
        decisions[each.step_id].append(told)
    details = hand_over.step_details(steps, locale)
    return [
        _step(step, decisions[step.id], locale)
        | details[step.id]
        | {"skip_reason": skipped.why(request, step, user_id)}
        for step in steps
    ]


def current(steps):
    """The step that waits for a decision, if there is one."""
    return next((step for step in steps if step.state == Step.State.ACTIVE), None)


def waiting_for(step):
    """The approvers, each followed by whoever stands in for them. Nobody is in it twice."""
    found = [person for one in step.assignments.all() if one.state == Asked.WAITING for person in _askable(one)]
    return [rows.person(person) for person in dict.fromkeys(found)]


def _askable(assignment):
    return [person for person in (assignment.approver, assignment.stand_in) if person]


def _step(step, decisions, locale):
    asked = [one for one in step.assignments.all() if one.approver]
    needed = _needed(step, asked)
    return {
        "number": step.number,
        "name": i18n.name(step.name_en, step.name_ar, locale),
        "rule": step.rule,
        "state": STATES.get(step.state, step.state),
        "flagged": step.flagged_fallback,
        "since": step.activated_at,
        "approvers": [
            {
                **rows.person(one.approver),
                "state": one.state,
                "as": hand_over.assigned_as(one),
                "stand_in": rows.person(one.stand_in) if one.state == Asked.WAITING else None,
            }
            for one in asked
        ],
        "decisions": decisions,
        "progress": {
            "approved": needed
            if step.state == Step.State.COMPLETE
            else sum(
                1 + len(one.get("also_counts_for", ())) for one in decisions if one["decision"] == Decision.Kind.APPROVE
            ),
            "of": needed,
        },
    }


def _needed(step, asked):
    """How many approvals complete it."""
    return (
        1
        if step.rule == Step.Rule.ANY
        else sum(one.state != Asked.REMOVED and not hand_over.handed_to(one) for one in asked)
    )


@rows.register_pz
def _in_lists(requests, user_id):
    """The status of a request that waits for approval says at which step, and for whom."""
    waiting = [request for request in requests if request.status.standard == Standard.WAITING_FOR_APPROVAL]
    if not waiting:
        return {}
    locale, steps, found = i18n.current_locale(), steps_of(*waiting), {}
    details = hand_over.step_details([step for group in steps.values() if (step := current(group))], locale)
    for request in waiting:
        step, status = current(steps[request.pk]), request.status
        if step is None:
            continue
        name = i18n.label(step.name_en, step.name_ar, locale)
        at = {"number": step.number, "of": len(steps[request.pk]), "name": name}
        found[request.pk] = {
            "step": at | details[step.id],
            "waiting_for": waiting_for(step),
            "status": {
                "standard": status.standard,
                "label": i18n.label(status.name_en, status.name_ar, locale),
                "phrase": i18n.t("approvals.blocked" if request.blocked else "approvals.waiting", locale, **at),
            },
        }
    return found


@detail.register_pz
def _on_its_page(requests, user_id):
    sent = [request for request in requests if request.submitted_at]
    return {request.pk: {"route": _route(request, steps_of(request)[request.pk], user_id)} for request in sent}


def _route(request, steps, user_id):
    standard = request.status.standard
    by = rows.person(request.sender)
    return [
        {"kind": "submitted", "state": "finished", "at": request.submitted_at, "by": by},
        *({"kind": "step", **step} for step in shown(request, steps, user_id)),
        {"kind": "work", "state": WORK.get(standard, "not_started")},
        {"kind": "done", "state": DONE.get(standard, "not_started")},
    ]


def _before_sending(type):
    once = {}
    for step in chain.as_written(types.definition(type)["chain"]["steps"], type.department):
        for one in step["approvers"]:
            line = once.setdefault((one["label"], one["count"], one.get("id")), {**one, "steps": []})
            line["steps"].append(step["number"])
    return list(once.values())


def _worked_out(request):
    """Whom the steps ask, were asked in an earlier round, or will ask. Not the steps of the type as it is now."""
    asked = Assignment.objects.of(request).exclude(state__in=(Asked.REMOVED, Asked.CANCELLED)).select_related("step")
    theirs = defaultdict(list)
    for one in asked.order_by("step__number"):
        theirs[one.approver_id].append(one)
    stands_in = defaultdict(set)
    for id, number in Assignment.objects.stood_in().filter(request=request.pk).values_list("stand_in", "step__number"):
        if id not in theirs:
            stands_in[id].add(number)
    return [
        {
            **line,
            "steps": sorted({one.step.number for one in theirs[line["id"]]}),
            # Until their first step begins they cannot open it.
            "begun": any(one.step.activated_at for one in theirs[line["id"]]),
            "as": next(
                (role for one in theirs[line["id"]] if (role := hand_over.assigned_as(one)) != "approver"), None
            ),
        }
        for line in readers.by_name(theirs.keys())
    ] + [
        {**line, "steps": sorted(stands_in[line["id"]]), "begun": True, "as": "stand_in"}
        for line in readers.by_name(stands_in.keys())
    ]


readers.register("approvers", _before_sending, of_sent=_worked_out)
