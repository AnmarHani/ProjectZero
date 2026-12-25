# SPDX-License-Identifier: AGPL-3.0-only

"""What has happened to a request, as everybody who may open it reads it beside the comments.

A line names a status, a step, a question or a person that its page shows too. What only some of the readers may know
is left out for all of them: that there is a private note or a file in one, and that a field of the department was
changed.
"""

from datetime import timedelta
from uuid import UUID

from projectzero.core import i18n
from projectzero.org.models import Team
from projectzero.req import hand_over, rows, types
from projectzero.req.content import files, issue
from projectzero.req.models import Assignment, Decision, Status, Step
from projectzero.req.service import files as opened
from plane.db.models import User

Standard = Status.Standard

# A decision says these, with its reason.
_DECIDED = {Standard.REJECTED, Standard.CHANGES_REQUESTED}
_BY_STATUS = {
    Standard.RESOLVED: "resolved",
    Standard.CLOSED: "closed",
    Standard.CANCELLED: "cancelled",
}
# What follows from giving a request to somebody, or taking it away, is part of that.
_WITH_ASSIGNMENT = {Standard.OPEN, Standard.IN_PROGRESS}
_AT_ONCE = timedelta(seconds=2)


def of(request, user_id):
    """The oldest first. Of a draft there is nothing to tell."""
    if request.submitted_at is None:
        return []
    locale = i18n.current_locale()
    lines = [
        *_history(request, locale),
        *_approval(request, locale),
        *(
            {
                "id": file.id,
                "kind": "file_added",
                "at": file.created_at,
                "by": file.created_by,
                "file": files.shown(file),
            }
            for file in opened.on_request(user_id, request)
        ),
    ]
    named = {line[key] for line in lines for key in ("by", "for", "who") if isinstance(line.get(key), UUID)}
    named |= {id for line in lines for key in ("to", "also_for") for id in line.get(key, ())}
    people = User.objects.in_bulk(named)

    def person(value):
        return rows.person(people.get(value) if isinstance(value, UUID) else value)

    for line in lines:
        line |= {key: person(line[key]) for key in ("by", "for", "who") if key in line}
        for key in {"to", "also_for"} & line.keys():
            line[key] = [one for id in line[key] if (one := person(id))]
    return sorted(lines, key=lambda line: line["at"])


def _history(request, locale):
    found, given = [], None
    questions = _questions(request, locale)
    statuses = {}
    for row in Status.objects.filter(department=request.department_id):
        statuses |= {row.id: row} | ({row.standard: row} if row.is_system else {})
    for row in issue.history(request):
        line = {"id": row.id, "at": row.created_at, "by": row.actor}
        match row.field:
            case "assignees":
                given = row
                old, new = row.old_value and UUID(row.old_value), row.new_value and UUID(row.new_value)
                kind = "released" if not new else "taken" if new == row.actor_id else "assigned"
                found.append({**line, "kind": kind, "who": new or old})
            case "status":
                follows = given and row.created_at - given.created_at < _AT_ONCE
                is_own = row.old_value == row.new_value
                if follows and not is_own and {row.old_value, row.new_value} <= _WITH_ASSIGNMENT:
                    continue
                if kind := _moved(row.old_value, row.new_value):
                    found.append({**line, **kind})
                    if kind["kind"] == "sent" and request.requester_id != row.actor_id:
                        found[-1]["for"] = request.requester
                    if kind["kind"] == "status" and (
                        status := statuses.get(row.new_identifier) or statuses.get(row.new_value)
                    ):
                        found[-1]["status"] = i18n.name(status.name_en, status.name_ar, locale)
            case "priority":
                found.append({**line, "kind": "priority", "priority": row.new_value})
            case "shared":
                found.append({**line, "kind": row.new_value} | ({"reason": row.comment} if row.comment else {}))
            case "team":
                found.append({**line, "kind": "team", "team": row.new_value})
            case "task":
                # Which task, only those know who may open it.
                found.append({**line, "kind": f"task_{row.new_value}"})
            case issue.ANSWER if row.new_value in questions:
                last = found[-1] if found else {}
                if last.get("kind") != "answers_changed":
                    last = {**line, "kind": "answers_changed", "questions": []}
                    found.append(last)
                if questions[row.new_value] not in last["questions"]:
                    last["questions"].append(questions[row.new_value])
    return _with_teams(found, locale)


def _moved(before, after):
    if before in (Standard.DRAFT, Standard.CHANGES_REQUESTED) and after != Standard.CANCELLED:
        return {"kind": "sent" if before == Standard.DRAFT else "sent_again"}
    if after in _DECIDED:
        return None
    if kind := _BY_STATUS.get(after):
        return {"kind": kind}
    if before == Standard.RESOLVED:
        return {"kind": "reopened"}
    return {"kind": "opened" if before == Standard.WAITING_FOR_APPROVAL else "status"}


def _questions(request, locale):
    """What the lines call them. The name of the title is a text of the page, so it has none."""
    asked = types.questions_of(request.type_version.definition)
    return {"title": None} | {
        one["field_id"]: i18n.name(one["label"]["en"], one["label"]["ar"], locale) for one in asked
    }


def _with_teams(lines, locale):
    ids = [line["team"] for line in lines if line.get("team")]
    names = {str(team.id): i18n.name(team.name_en, team.name_ar, locale) for team in Team.objects.filter(id__in=ids)}
    return [{**line, "team": names.get(line["team"])} if "team" in line else line for line in lines]


def _approval(request, locale):
    steps = {step.id: step for step in Step.objects.of(request)}

    def about(step):
        return {"number": step.number, "name": i18n.name(step.name_en, step.name_ar, locale)}

    for step in steps.values():
        if step.activated_at:
            yield {"id": step.id, "kind": "step_started", "at": step.activated_at, "by": None, "step": about(step)}
        if step.handed_over_at:
            asked = Assignment.objects.of(request).filter(step=step)
            to = [one.approver_id for one in asked if one.approver_id and hand_over.handed_to(one)]
            line = {"kind": "handed_over", "at": step.handed_over_at, "by": None, "step": about(step), "to": to}
            yield {"id": f"{step.id}:handed_over", **line}
    for made in Decision.objects.of(request):
        yield {
            "id": made.id,
            "kind": "decided",
            "at": made.decided_at,
            "by": made.decided_by,
            "for": made.on_behalf_of,
            "also_for": [UUID(id) for id in made.also_counts_for],
            "step": about(steps[made.step_id]),
            "decision": made.decision,
            "comment": made.comment,
        }
