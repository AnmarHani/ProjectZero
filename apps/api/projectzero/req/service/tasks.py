# SPDX-License-Identifier: AGPL-3.0-only

"""Work items of projects that a request led to. Those who resolve such requests or manage them link them. Each side
names the other only to those who may open it: the others learn that there is a task, or a request, and nothing else."""

from collections import defaultdict

from projectzero.core import audit, by_token
from projectzero.core.errors import NotFound, Refused
from projectzero.items import second_names
from projectzero.org import access
from projectzero.req import queues, rows, types
from projectzero.req.content import issue
from projectzero.req.models import Request, Task
from projectzero.req.service import lifecycle
from projectzero.req.service.base import locked
from plane.db.models import Issue, IssueAssignee

audit.register_action("request.task_linked", "request", keys=("task",))
audit.register_action("request.task_unlinked", "request", keys=("task",))


def may_link(request, user_id):
    """Once it is open, as nobody works on it before."""
    return request.opened_at is not None and (
        lifecycle.manages(request, user_id) or user_id in types.resolvers(request.type)
    )


def link(user, request_id, task):
    """A work item that the person may open in a project. Linking it again changes nothing."""
    with locked(request_id, user.id) as request:
        if not may_link(request, user.id):
            raise Refused()
        found = _readable(user.id).filter(pk=task).first()
        if found is None:
            raise NotFound()
        if Task.objects.of(request).filter(issue=found).exists():
            return request
        Task.objects.of(request).create(request=request, issue=found)
        _recorded("linked", request, user, found.pk)
    return request


def unlink(user, request_id, link):
    """By the ID of the link, which also those see who may not open the task."""
    with locked(request_id, user.id) as request:
        if not may_link(request, user.id):
            raise Refused()
        found = Task.objects.of(request).filter(pk=link).first()
        if found is None:  # Pressed twice, or the task is gone.
            return request
        found.delete()
        _recorded("unlinked", request, user, found.issue_id)
    return request


def of(request, user_id):
    """The tasks of a request that the person may open, the oldest first. A task they may not open is only a line."""
    links = list(
        Task.objects.of(request)
        .filter(issue__deleted_at=None)
        .select_related("issue__project", "issue__state")
        .order_by("created_at", "pk")
    )
    ids = [link.issue_id for link in links]
    shown = set(_readable(user_id).filter(pk__in=ids).values_list("pk", flat=True)) if by_token.allows("work") else ()
    people = defaultdict(list)
    for row in IssueAssignee.objects.filter(issue__in=shown).select_related("assignee").order_by("created_at", "id"):
        people[row.issue_id].append(rows.person(row.assignee))
    arabic = second_names.read("state", {link.issue.state_id for link in links if link.issue_id in shown})

    def state(row):
        return row and {"name": row.name, "name_ar": arabic.get(row.pk, ""), "color": row.color, "group": row.group}

    def task(item):
        return {
            "id": item.pk,
            "project_id": item.project_id,
            "number": queues.number(item),
            "name": item.name,
            "state": state(item.state),
            "assignees": people[item.pk],
        }

    return [{"id": link.pk, "task": task(link.issue) if link.issue_id in shown else None} for link in links]


def requests_of(user_id, task):
    """The requests that led to a work item that the person may open in a project, the oldest first. A request they may
    not open is only a line."""
    if not _readable(user_id).filter(pk=task).exists():
        raise NotFound()
    links = list(Task.objects.of_task(task).order_by("created_at", "pk"))
    found = Request.objects.visible_to(user_id).filter(pk__in=[link.request_id for link in links])
    shown = {one.pk: one for one in found.select_related("issue__project")}

    def request(one):
        return one and {"id": one.pk, "number": queues.number(one.issue), "name": one.issue.name}

    return [{"id": link.pk, "request": request(shown.get(link.request_id))} for link in links]


def _readable(user_id):
    """Work items of the projects that the person reads through a role. A queue is no such project."""
    return Issue.objects.filter(project__in=access.readable(user_id)[0])


def _recorded(what, request, user, task_id):
    """The history says that there is a task, and the log which, for those who may read it."""
    issue.log(request, user, "task", None, what)
    audit.record(
        f"request.task_{what}",
        actor=user,
        target_id=request.pk,
        target_ref=queues.number(request.issue),
        department_id=request.department_id,
        private=True,
        after={"task": task_id},
    )
