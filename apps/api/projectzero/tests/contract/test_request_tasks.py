# SPDX-License-Identifier: AGPL-3.0-only

"""Tasks of projects that a request led to: who links them, and what each side tells whom."""

from types import SimpleNamespace

import pytest
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.req.models import Task
from projectzero.tests.desk import as_if, caller, desk, send, staff  # noqa: F401
from projectzero.tests.give import give
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("queue")]


@pytest.fixture
def work(workspace, desk, staff):  # noqa: F811
    """Omar works in the project Website, which Huda reads. Nobody else has a role there."""
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    todo = State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#333333")
    task = Issue.objects.create(project=project, name="Order the laptop", state=todo)
    IssueAssignee.objects.create(issue=task, assignee=desk.omar, project=project)
    give(desk.omar, "editor", {"project": project.id})
    give(staff["Huda"], "reader", {"project": project.id})
    request = send(desk.sara, desk.laptop)
    return SimpleNamespace(project=project, task=task, request=request, path=f"requests/{request.pk}/")


def press(user, work, command, body):
    return caller(user)("POST", f"{work.path}{command}/", body)


def link(user, work, task=None):
    return press(user, work, "link-task", {"task": str((task or work.task).pk)})


def tasks(user, work):
    response = caller(user)("GET", work.path)
    assert response.status_code == 200, response.content
    return response.json()["pz"]["tasks"]


def requests_of(user, task):
    return caller(user)("GET", f"items/{task.pk}/requests/")


def kinds(user, work):
    return [line["kind"] for line in caller(user)("GET", f"{work.path}activity/").json()["results"]]


def test_a_resolver_links_a_task_and_each_side_names_the_other_to_who_may_open_it(work, desk, staff):  # noqa: F811
    assert "link_tasks" in caller(desk.omar)("GET", work.path).json()["pz"]["actions"]
    assert "link_tasks" not in caller(desk.sara)("GET", work.path).json()["pz"]["actions"]
    assert link(desk.omar, work).status_code == 200
    assert link(desk.omar, work).status_code == 200  # Pressed twice.
    [made] = Task.objects.system("test").all()
    assert tasks(desk.omar, work) == [
        {
            "id": str(made.pk),
            "task": {
                "id": str(work.task.pk),
                "project_id": str(work.project.pk),
                "number": "WEB-1",
                "name": "Order the laptop",
                "state": {"name": "Todo", "name_ar": "", "color": "#333333", "group": "unstarted"},
                "assignees": [{"id": str(desk.omar.id), "display_name": "Omar"}],
            },
        }
    ]
    # Sara cannot open the project, so she learns that there is a task and nothing about it.
    assert tasks(desk.sara, work) == [{"id": str(made.pk), "task": None}]

    answer = requests_of(desk.omar, work.task)
    assert answer.status_code == 200, answer.content
    shown = {"id": str(work.request.pk), "number": "IT-1", "name": "For the new colleague"}
    assert answer.json() == {"results": [{"id": str(made.pk), "request": shown}]}
    # Huda reads the task and may not open the request.
    assert requests_of(staff["Huda"], work.task).json() == {"results": [{"id": str(made.pk), "request": None}]}
    assert requests_of(staff["Lina"], work.task).status_code == 404
    assert requests_of(desk.sara, work.task).status_code == 404

    assert kinds(desk.sara, work)[-1] == "task_linked"
    [entry] = AuditEntry.objects.filter(action="request.task_linked")
    assert (entry.actor_id, entry.target_ref, entry.after) == (desk.omar.id, "IT-1", {"task": str(work.task.pk)})


def test_only_resolvers_and_department_managers_link_tasks_that_they_may_open(work, desk, staff):  # noqa: F811
    assert link(desk.sara, work).status_code == 403
    for stranger in (staff["Huda"], staff["Lina"]):
        assert link(stranger, work).status_code == 404
    # Mona manages the department and cannot open the project yet.
    assert link(desk.mona, work).status_code == 404
    give(desk.mona, "reader", {"project": work.project.id})
    assert link(desk.mona, work).status_code == 200

    elsewhere = Project.objects.create(name="Finance", identifier="FIN", workspace=work.project.workspace, network=0)
    closed = Issue.objects.create(project=elsewhere, name="Budget")
    queue_item = Issue.objects.get(pk=send(desk.sara, desk.laptop).pk)
    for task in (closed, queue_item):
        assert link(desk.omar, work, task).status_code == 404
    assert Task.objects.system("test").count() == 1

    [made] = tasks(desk.omar, work)
    assert press(desk.sara, work, "unlink-task", {"link": made["id"]}).status_code == 403
    assert press(desk.omar, work, "unlink-task", {"link": made["id"]}).status_code == 200
    assert press(desk.omar, work, "unlink-task", {"link": made["id"]}).status_code == 200
    assert tasks(desk.omar, work) == []
    assert kinds(desk.sara, work)[-2:] == ["task_linked", "task_unlinked"]
    assert AuditEntry.objects.get(action="request.task_unlinked").after == {"task": str(work.task.pk)}

    # Before it is open nobody works on it, and the department's manager reads it without linking.
    as_if(work.request, opened_at=None)
    assert link(desk.omar, work).status_code == 404
    assert link(desk.mona, work).status_code == 403


def test_a_deleted_task_leaves_the_list(work, desk):  # noqa: F811
    assert link(desk.omar, work).status_code == 200
    Issue.all_objects.filter(pk=work.task.pk).update(deleted_at=timezone.now())
    assert tasks(desk.omar, work) == []
    assert requests_of(desk.omar, work.task).status_code == 404
    Issue.all_objects.filter(pk=work.task.pk).delete()
    assert Task.objects.system("test").count() == 0
