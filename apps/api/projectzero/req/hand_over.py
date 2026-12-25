# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Working-time targets and the people who can cover a step."""

from uuid import UUID

from django.db import transaction
from django.utils import timezone

from projectzero.core import audit
from projectzero.core.calendar import add_working_time, calendars_of, working_minutes_between
from projectzero.org import people
from projectzero.org.access import managers
from projectzero.org.models import Team, TeamMember
from projectzero.req import approvers, chain, events, standins
from projectzero.req.content import issue
from projectzero.req.models import Assignment, Step

audit.register_action("approval.step_late", "request", keys=("step_id",))
audit.register_action("approval.step_handed_over", "request", keys=("step_id", "approver_ids"))


def definition(step, request):
    definitions = request.type_version.definition["chain"]["steps"] if request.type_version_id else []
    return chain.normalized(definitions[step.number - 1] if 1 <= step.number <= len(definitions) else {})


def _alternatives(lines, request):
    """Expand at hand-over, without substituting the requester's manager for the requester."""
    ids = {UUID(line["id"]) for line in lines if line["kind"] == "person"}
    teams = [line["id"] for line in lines if line["kind"] == "team"]
    ids.update(TeamMember.objects.filter(team_id__in=teams).values_list("user_id", flat=True))
    return _available(ids, request)


def _available(ids, request):
    eligible = set(ids) - approvers.of_the_request(request)
    return set(people.active().filter(id__in=eligible).values_list("id", flat=True))


def approvers_for(step, request, known=None):
    """Keep the original expansion at activation, but put alternatives ahead of the ordinary fallback."""
    if known is None:
        found = approvers.resolve(step, request)
    else:
        found = approvers.settle([(id, line) for id, lines in known.items() for line in lines], request)
    if (found.flagged or found.blocked) and step.get("alternative"):
        if ids := _alternatives(step["alternative"], request):
            return approvers.Found({id: [{"kind": "alternative"}] for id in ids}, flagged=True)
    return found


def assigned_as(assignment):
    for source in assignment.sources:
        if source["kind"] in ("fallback", "alternative", "managers", "stand_in"):
            return source["kind"]
    return "approver"


def handed_to(assignment):
    return any(source.get("hand_over") for source in assignment.sources)


def deadlines(start, minutes, calendar):
    return add_working_time(start, minutes / 2, calendar), add_working_time(start, minutes, calendar)


def set_deadlines(step, request, target):
    if target:
        id = request.department.calendar_id
        step.remind_at, step.escalate_at = deadlines(step.activated_at, target["minutes"], calendars_of([id])[id])


def step_details(steps, locale):
    """Load the names and calendars for the full page at once."""
    definitions = {step.id: definition(step, step.request) for step in steps}
    lines = [line for value in definitions.values() for line in value["alternative"]]
    users = people.active().filter(id__in=[line["id"] for line in lines if line["kind"] == "person"])
    teams = Team.objects.labelled(locale).filter(id__in=[line["id"] for line in lines if line["kind"] == "team"])
    labels = {str(id): name for id, name in users.values_list("id", "display_name")}
    labels.update({str(team.id): team.label for team in teams})
    calendars = calendars_of(step.request.department.calendar_id for step in steps if definitions[step.id]["target"])
    now, result = timezone.now(), {}
    for step in steps:
        value = definitions[step.id]
        target = value["target"]
        calendar = calendars[step.request.department.calendar_id] if target else None
        due, end = step.escalate_at, step.completed_at or now
        state, late = "none", None
        if due and step.activated_at:
            if end >= due:
                state, late = "late", working_minutes_between(due, end, calendar)
            elif step.completed_at:
                state = "met"
            elif step.state == Step.State.ACTIVE:
                state = "running"
        result[step.id] = {
            "target": {
                "minutes": target and target["minutes"],
                "due_at": due,
                "state": state,
            },
            "late_minutes": late,
            "alternative": [
                {**line, "label": labels[line["id"]]} for line in value["alternative"] if line["id"] in labels
            ],
            "handed_over_at": step.handed_over_at,
        }
    return result


def _record(action, step, **ids):
    audit.record(
        action,
        actor=None,
        target_id=step.request_id,
        department_id=step.request.department_id,
        private=True,
        after={"step_id": step.id, **ids},
    )


def check_target(step, now):
    """The caller has locked the request and re-read this active step."""
    if step.remind_at and now >= step.remind_at and not step.reminded_at:
        step.reminded_at = now
        events.emit("step_reminder", step.request, step=step)
    if step.escalate_at and now >= step.escalate_at and not step.late_notified_at:
        step.late_notified_at = now
        _record("approval.step_late", step)
        events.emit("step_late", step.request, step=step)
        hand_over(step)
    step.save(update_fields=["reminded_at", "late_notified_at", "updated_at"])


@transaction.atomic
def hand_over(step):
    """Ask others alongside the original approvers, inside the locked request's transaction."""
    request = step.request
    if step.handed_over_at or step.state != Step.State.ACTIVE or not step.late_notified_at:
        return
    settings = definition(step, request)
    if not settings["hand_over"] or not settings["target"]:
        return
    rows = Assignment.objects.of(request).filter(step=step)
    known = set(rows.exclude(state=Assignment.State.REMOVED).values_list("approver_id", flat=True))
    ids = _alternatives(settings["alternative"], request)
    role = "alternative"
    if not ids:
        ids = _available(managers.department_managers(request.department_id), request)
        role = "managers"
    # Someone already asked counts as eligible. A duplicate line must not cause a wider hand-over.
    ids -= known
    if not ids:
        return
    active = Step.objects.of(request).filter(pk=step.pk, state=Step.State.ACTIVE, handed_over_at=None)
    if not active.update(handed_over_at=step.late_notified_at, updated_at=timezone.now()):
        return
    step.handed_over_at = step.late_notified_at
    for id in sorted(ids):
        rows.update_or_create(
            request=request,
            step=step,
            approver_id=id,
            defaults={"sources": [{"kind": role, "hand_over": True}], "state": Assignment.State.WAITING},
        )
    if request.blocked:
        request.blocked = False
        request.save(update_fields=["blocked", "updated_at"])
    approver_ids = list(map(str, sorted(ids)))
    _record("approval.step_handed_over", step, approver_ids=approver_ids)
    issue.log(request, None, "approval.step_handed_over", str(step.id), ",".join(approver_ids))
    events.emit("step_handed_over", request, step=step, approvers=ids)
    standins.refresh(request)
