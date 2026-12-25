# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A team beside the assignees, never a source of access."""

import json
from collections import defaultdict
from functools import partial

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from projectzero.core import audit, hooks, i18n, notify
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import DEPT_REQUESTS_RESOLVE, PROJECT, PROJECT_ITEMS_WRITE, TYPE
from projectzero.items import status_sets
from projectzero.items.team_work_models import TeamWork
from projectzero.org import access, teams
from projectzero.org.access import places, read, usage
from projectzero.org.models import Department, Team, TeamMember
from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activities_task import issue_activity
from plane.db.models import Issue, IssueActivity, IssueAssignee
from plane.utils.host import base_host

ARRIVED = "team_work.arrived"
notify.register_kind(ARRIVED, label_key="team_work.notice_kind")
audit.register_action("item.team_changed", "work_item", keys=("team",))


def eligible(place):
    spot = places.key(place)
    permission = PROJECT_ITEMS_WRITE if PROJECT in place else DEPT_REQUESTS_RESOLVE
    named = read.named_teams(permission, [spot])
    return Team.objects.filter(pk__in=named[spot]).labelled(i18n.current_locale())


def for_new_project(parent):
    """Teams whose grants will reach a project before it has a row of its own."""
    named = read.named_teams(PROJECT_ITEMS_WRITE, [parent], child_kind=PROJECT)
    return Team.objects.filter(pk__in=named[parent])


def _team(team):
    return {"id": team.id, "label": i18n.label(team.name_en, team.name_ar, i18n.current_locale())}


def for_issues(issue_ids):
    rows = TeamWork.objects.filter(issue_id__in=issue_ids).select_related("team")
    return {row.issue_id: _team(row.team) for row in rows}


def for_issue(issue_id):
    return for_issues([issue_id]).get(issue_id)


def may_take(user_id, issue_id):
    membership = TeamMember.objects.filter(user_id=user_id).values("team")
    return not TeamWork.objects.filter(issue_id=issue_id).exclude(team_id__in=membership).exists()


def set_team(actor, issue, team_id, place, *, number=None):
    """Called after permission checks, under the task or request row lock. Assignees stay as they are."""
    old = TeamWork.objects.filter(issue=issue).values_list("team_id", flat=True).first()
    if old == team_id:
        return False
    if team_id:
        team = eligible(place).select_for_update(of=("self",)).filter(pk=team_id).first()
        if not team:
            raise Invalid("invalid_team", message_key="team_work.invalid_team")
        TeamWork.objects.update_or_create(
            issue=issue, defaults={"team": team, "given_by": actor, "given_at": timezone.now()}
        )
    else:
        TeamWork.objects.filter(issue=issue).delete()
    IssueActivity.objects.create(
        project=issue.project,
        issue=issue,
        actor=actor,
        verb="updated",
        field="team",
        old_value=old,
        new_value=team_id,
        epoch=timezone.now().timestamp(),
    )
    audit.record(
        "item.team_changed",
        actor=actor,
        target_id=issue.pk,
        project_id=issue.project_id,
        before={"team": old},
        after={"team": team_id},
    )
    if team_id and not IssueAssignee.objects.filter(issue=issue).exists():
        link = (
            {"type": "request", "number": number}
            if number
            else {"type": "work_item", "id": str(issue.id), "project_id": str(issue.project_id)}
        )
        notify.send(
            ARRIVED,
            teams.member_ids(team_id),
            item_id=issue.id,
            title_key="team_work.notice_title",
            text_key="team_work.notice_text",
            params={"name": number or issue.name},
            open=link,
        )
    return True


def task(user, issue_id, *, writing=False):
    """A task in an accessible project. A department queue never answers as a project."""
    projects, _ = access.readable(user.id)
    rows = Issue.issue_objects.filter(project__in=projects, pk=issue_id).select_related("project", "state")
    if writing:
        rows = rows.select_for_update(of=("self",))
    item = rows.first()
    if not item:
        raise NotFound()
    if writing and not access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: item.project_id}):
        raise Refused()
    return item


def assignees(issue_ids):
    result = defaultdict(list)
    rows = IssueAssignee.objects.filter(issue_id__in=issue_ids).select_related("assignee").order_by("created_at", "id")
    for row in rows:
        result[row.issue_id].append({"id": row.assignee_id, "display_name": row.assignee.display_name})
    return result


def _can(user_id, assigned, member):
    if any(person["id"] == user_id for person in assigned):
        return ["leave"]
    if member:
        return ["join" if assigned else "take"]
    return []


def answer(user, issue):
    assigned = assignees([issue.pk])[issue.pk]
    can = []
    if access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: issue.project_id}):
        can = ["set", *_can(user.id, assigned, may_take(user.id, issue.pk))]
    return {"team": for_issue(issue.pk), "assignees": assigned, "can": can}


def assign(user, issue, command):
    """Use Plane's own write and its activity task, after locking the issue and validating team membership."""
    current = assignees([issue.pk])[issue.pk]
    member = may_take(user.id, issue.pk)
    if not member and command != "leave":
        raise Refused()
    if command == "take" and current:
        raise Conflict("already_taken", {"by": current[0]}, message_key="team_work.already_taken")
    if command not in _can(user.id, current, member):
        raise Conflict("assignment_changed", message_key="team_work.assignment_changed")

    before = [str(person["id"]) for person in current]
    wanted = [id for id in before if id != str(user.id)] if command == "leave" else [*before, str(user.id)]
    data = {"assignee_ids": wanted}
    update = IssueCreateSerializer(issue, data=data, partial=True, context={"project_id": issue.project_id})
    update.is_valid(raise_exception=True)
    # A membership projection can change while the item is open. Refuse rather than silently dropping an assignee.
    if set(map(str, update.validated_data["assignee_ids"])) != set(wanted):
        raise Conflict("assignment_changed", message_key="team_work.assignment_changed")
    update.save()
    transaction.on_commit(
        partial(
            issue_activity.delay,
            type="issue.activity.updated",
            requested_data=json.dumps(data),
            actor_id=str(user.id),
            issue_id=str(issue.pk),
            project_id=str(issue.project_id),
            current_instance=json.dumps({"assignee_ids": before}),
            epoch=int(timezone.now().timestamp()),
            notification=True,
            origin=base_host(None, is_app=True),
        ),
        robust=True,
    )


def _tasks(user, ids):
    projects, _ = access.readable(user.id)
    tasks = list(
        Issue.issue_objects.filter(id__in=ids, project__in=projects)
        .exclude(state__group__in=status_sets.FINISHED)
        .select_related("project", "state__pz_status__status")
    )
    assigned = assignees([task.id for task in tasks])
    result = {}
    for item in tasks:
        project = item.project
        people = assigned[item.id]
        writable = access.can(user.id, PROJECT_ITEMS_WRITE, {PROJECT: project.id})
        result[item.id] = {
            "kind": "task",
            "id": item.id,
            "ref": f"{project.identifier}-{item.sequence_id}",
            "name": item.name,
            "place": {"kind": "project", "id": project.pk, "label": project.name},
            "status": {
                "group": status_sets.group(item.state) if item.state else "unstarted",
                "label": item.state.name if item.state else "",
            },
            "assignees": people,
            "target": None,
            "due": item.target_date,
            "can": _can(user.id, people, True) if writable else [],
        }
    return result


def mine(user):
    """Intersect ordinary visibility with team membership and still-effective named grants."""
    rows = list(
        TeamWork.objects.filter(team__members__user=user, issue__deleted_at=None)
        .annotate(project_id=F("issue__project_id"))
        .select_related("team")
        .order_by("given_at", "issue_id")
    )
    if not rows:
        return []
    queues = set(Department.objects.exclude(queue_project=None).values_list("queue_project_id", flat=True))
    tasks = _tasks(user, [row.issue_id for row in rows if row.project_id not in queues])
    queued = [row.issue_id for row in rows if row.project_id in queues]
    requests = hooks.call("team_request_rows", user, queued, default={}) if queued else {}
    project_spots = {id: (PROJECT, item["place"]["id"]) for id, item in tasks.items()}
    type_spots = {id: (TYPE, item.pop("type_id")) for id, item in requests.items()}
    named = read.named_teams(PROJECT_ITEMS_WRITE, set(project_spots.values()))
    named.update(read.named_teams(DEPT_REQUESTS_RESOLVE, set(type_spots.values())))
    spots, items = project_spots | type_spots, tasks | requests
    grouped = {}
    for row in rows:
        if row.issue_id in items and row.team_id in named[spots[row.issue_id]]:
            group = grouped.setdefault(row.team_id, {"team": _team(row.team), "items": []})
            group["items"].append(items[row.issue_id])
    for group in grouped.values():
        group["items"].sort(key=lambda item: bool(item["assignees"]))
    return sorted(grouped.values(), key=lambda group: group["team"]["label"].casefold())


@usage.register_source
def _uses(team):
    # An item in the trash can still be restored and retains its team.
    projects = TeamWork.objects.filter(team=team).values_list("issue__project_id", flat=True).distinct()
    return [{"kind": "items", "place": {PROJECT: project}} for project in projects]
