# SPDX-License-Identifier: AGPL-3.0-only

"""What waits for the decision of a person and what they decided: rows of requests, one for each time they were asked.
The tab "Approvals" of "Your work" shows them."""

from django.db.models import Case, Count, OuterRef, Subquery, Value, When

from projectzero.core import i18n, worktabs
from projectzero.org import leave
from projectzero.req import actions, detail, hand_over, rows
from projectzero.req.models import Assignment, Decision, Request, Step
from projectzero.req.service.drafts import is_sent_back
from plane.db.models import User


def waiting(user_id):
    """What waits for them and for those they stand in for, the one that waits longest first. One decision counts
    wherever they are asked in a step, so it is here once."""
    turn = Assignment.objects.turn_of(user_id).filter(state=Assignment.State.WAITING)
    own_first = Case(When(approver=user_id, then=Value(0)), default=Value(1))
    once = turn.filter(step=OuterRef("step")).order_by(own_first, "id").values("id")[:1]
    return (
        (turn & Assignment.objects.visible_to(user_id))
        .filter(id=Subquery(once))
        .select_related("approver", "step__request__type_version", "step__request__department")
        .order_by("step__activated_at", "id")
    )


def decided(user_id):
    """Their decisions, the newest first."""
    return Decision.objects.visible_to(user_id).filter(decided_by=user_id).order_by("-decided_at", "id")


def of_waiting(assignments, user_id):
    return _rows([(assignment, None) for assignment in assignments], user_id)


def of_decided(decisions, user_id):
    decisions = list(decisions)
    asked = Assignment.objects.visible_to(user_id).select_related(
        "step__request__type_version", "step__request__department"
    )
    asked = asked.in_bulk([decision.assignment_id for decision in decisions])
    return _rows([(asked[decision.assignment_id], decision) for decision in decisions], user_id)


def _rows(entries, user_id):
    request_ids = {assignment.request_id for assignment, _ in entries}
    found = rows.rows(Request.objects.visible_to(user_id).filter(pk__in=request_ids), user_id)
    row_of = {row["id"]: row for row in found}
    steps = Step.objects.visible_to(user_id).filter(request__in=request_ids)
    counted = steps.values_list("request", "cycle").annotate(Count("id"))
    of = {(request_id, cycle): count for request_id, cycle, count in counted}
    locale, listed = i18n.current_locale(), []
    details = hand_over.step_details([assignment.step for assignment, _ in entries], locale)
    for_whom = _for_whom([assignment for assignment, decision in entries if not decision], user_id)
    for_whom |= _decided_for([decision for _, decision in entries if decision])
    for assignment, decision in entries:
        row, step = row_of[assignment.request_id], assignment.step
        shown = {
            "id": assignment.id,
            "as": hand_over.assigned_as(assignment),
            "step": {
                **details[step.id],
                "number": step.number,
                "of": of[assignment.request_id, step.cycle],
                "name": i18n.label(step.name_en, step.name_ar, locale),
            },
            "waiting_since": step.activated_at,
            "for": for_whom.get(assignment.id),
        }
        if decision:
            shown["decision"] = {
                "decision": decision.decision,
                "comment": decision.comment,
                "at": decision.decided_at,
            }
        listed.append({**row, "pz": {**row["pz"], "assignment": shown}})
    return listed


def _for_whom(assignments, user_id):
    """`{assignment ID: the approver on leave}` where the person decides in their place, with the last day of it."""
    lent = [one for one in assignments if one.approver and one.approver_id != user_id]
    away = leave.on_leave() if lent else {}
    return {
        one.id: {
            **rows.person(one.approver),
            "until": away[one.approver_id].ends_on if one.approver_id in away else None,
        }
        for one in lent
    }


def _decided_for(decisions):
    lent = {decision.assignment_id: decision.on_behalf_of for decision in decisions if decision.on_behalf_of}
    people = User.objects.in_bulk(set(lent.values()))
    return {id: {**rows.person(people[of]), "until": None} for id, of in lent.items() if of in people}


def _of_request(request, user_id):
    return waiting(user_id).filter(request=request).first()


@detail.register_pz
def _my_assignment(requests, user_id):
    found = {}
    for request in requests:
        mine = _of_request(request, user_id)
        found[request.pk] = {
            "my_assignment": mine
            and {
                "id": mine.id,
                "as": hand_over.assigned_as(mine),
                "for": _for_whom([mine], user_id).get(mine.id),
                "step_number": mine.step.number,
                "step_name": i18n.label(mine.step.name_en, mine.step.name_ar, i18n.current_locale()),
            }
        }
    return found


@actions.provider
def _of_approval(request, user_id, lines):
    found = {"edit", "resubmit"} if is_sent_back(request, user_id) else set()
    return found | ({"decide"} if lines & {"approver", "stand_in"} and _of_request(request, user_id) else set())


def _tab(user_id):
    """For whoever was asked once. A step that has not begun is not told of."""
    stands_in = Assignment.objects.stood_in().filter(stand_in=user_id)
    if not Assignment.objects.asked(user_id).exists() and not stands_in.exists():
        return None
    count = waiting(user_id).count()
    return {"count": count, "sidebar": count}


worktabs.register("approvals", _tab)
