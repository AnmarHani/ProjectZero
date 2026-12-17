# SPDX-License-Identifier: AGPL-3.0-only

"""What waits for the decision of a person and what they decided: rows of requests, one for each time they were asked.
The tab "Approvals" of "Your work" shows them."""

from django.db.models import Count

from orgdesk.core import i18n, worktabs
from orgdesk.req import actions, detail, rows
from orgdesk.req.models import Assignment, Decision, Request, Step
from orgdesk.req.service.drafts import is_sent_back


def waiting(user_id):
    """Their assignments, the one that waits longest first."""
    theirs = Assignment.objects.asked(user_id) & Assignment.objects.visible_to(user_id)
    return theirs.filter(state=Assignment.State.WAITING).select_related("step").order_by("step__activated_at", "id")


def decided(user_id):
    """Their decisions, the newest first."""
    return Decision.objects.visible_to(user_id).filter(decided_by=user_id).order_by("-decided_at", "id")


def of_waiting(assignments, user_id):
    return _rows([(assignment, None) for assignment in assignments], user_id)


def of_decided(decisions, user_id):
    decisions = list(decisions)
    asked = Assignment.objects.visible_to(user_id).select_related("step")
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
    for assignment, decision in entries:
        row, step = row_of[assignment.request_id], assignment.step
        shown = {
            "id": assignment.id,
            "step": {
                "number": step.number,
                "of": of[assignment.request_id, step.cycle],
                "name": i18n.label(step.name_en, step.name_ar, locale),
            },
            "waiting_since": step.activated_at,
            "for": None,
        }
        if decision:
            shown["decision"] = {
                "decision": decision.decision,
                "comment": decision.comment,
                "at": decision.decided_at,
            }
        listed.append({**row, "od": {**row["od"], "assignment": shown}})
    return listed


def _of_request(request, user_id):
    return waiting(user_id).filter(request=request).first()


@detail.register_od
def _my_assignment(requests, user_id):
    found = {}
    for request in requests:
        mine = _of_request(request, user_id)
        found[request.pk] = {
            "my_assignment": mine
            and {
                "id": mine.id,
                "step_number": mine.step.number,
                "step_name": i18n.label(mine.step.name_en, mine.step.name_ar, i18n.current_locale()),
            }
        }
    return found


@actions.provider
def _of_approval(request, user_id, lines):
    found = {"edit", "resubmit"} if is_sent_back(request, user_id) else set()
    return found | ({"decide"} if "approver" in lines and _of_request(request, user_id) else set())


def _tab(user_id):
    """For whoever was asked once. A step that has not begun is not told of."""
    if not Assignment.objects.asked(user_id).exists():
        return None
    count = waiting(user_id).count()
    return {"count": count, "sidebar": count}


worktabs.register("approvals", _tab)
