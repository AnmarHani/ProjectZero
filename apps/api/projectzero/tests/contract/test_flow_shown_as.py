# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""Whose name stands on what an automation writes: its own, unless the step shows a person who had a part in it. The
rights, and the line in the audit log, are always those of its owner."""

import pytest
from django.contrib.auth import authenticate

from projectzero.auto.flow_models import Approval
from projectzero.core.audit_models import AuditEntry
from projectzero.org import automation_account, people
from projectzero.req.models import Assignment, Request
from projectzero.tests.desk import (  # noqa: F401
    REQUESTERS_MANAGER, answers, caller, desk, publish, staff, step as approval, with_steps,
)  # fmt: skip
from projectzero.tests.desk import person as entry
from projectzero.tests.flows import ROOT, draft, flow, make_task, node, settle, start
from projectzero.tests.give import give
from projectzero.tests.office import make_project
from plane.db.models import Issue, IssueActivity, IssueComment, Notification, Profile, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]
MANAGE = ["project.read", "project.items.write", "project.automation.manage"]
START = node("n1", "manual")
AUTOMATION = automation_account.ID


@pytest.fixture
def web(desk, workspace):
    """Sara owns automations here, and Omar may start them."""
    made = make_project(workspace, "Website", "WEB")
    for user in (desk.sara, desk.omar):
        give(user, MANAGE, {"project": made.id})
    return made


def person(user):
    return {"person": str(user.id)}


def work(web, **shown):
    """A task, a comment on it, a change of it, and it goes to whoever started all this."""
    new = {"item": "{{ steps.n2.task.id }}", **shown}
    return (
        node("n2", "task_create", project=str(web.id), title="Order boxes", **shown),
        node("n3", "task_comment", text="Boxes are low", **new),
        node("n4", "task_update", changes=[{"key": "priority", "value": "high"}], **new),
        node("n5", "task_assign", people=["starter"], **new),
    )


def names(issue):
    """Everybody whose name is on the task."""
    rows = IssueActivity.objects.filter(issue=issue).values_list("actor", flat=True)
    comments = IssueComment.objects.filter(issue=issue).values_list("actor", "created_by")
    return {issue.created_by_id, *rows, *(id for row in comments for id in row)}


def ask(type, **given):
    return node("n2", "request_create", type=str(type.id), title="Laptop", answers=answers(type), **given)


def sent():
    return Request.objects.system("test").order_by("-created_at").first()


def test_what_it_writes_is_its_own(desk, web):
    run = start(flow(desk.sara, web, START, *work(web)), desk.omar)
    assert run.status == "done", (run.error, run.steps.last().error_text)
    task = Issue.objects.get(name="Order boxes")
    assert names(task) == {AUTOMATION}
    # A person is responsible for it all the same.
    log = AuditEntry.objects.filter(target_id=task.id, action="item.automated")
    assert set(log.values_list("actor_id", flat=True)) == {desk.sara.id}
    comment = IssueComment.objects.get(issue=task)
    assert comment.comment_stripped.strip() == "Boxes are low"
    # "Whoever started it" is a person that steps can name.
    assert [each.id for each in task.assignees.all()] == [desk.omar.id]


@pytest.mark.parametrize("shown, who", [("owner", "sara"), ("starter", "omar")])
def test_a_step_can_show_who_had_a_part_in_it(desk, web, shown, who):
    who = getattr(desk, who)
    start(flow(desk.sara, web, START, *work(web, shown_as=shown)), desk.omar)
    task = Issue.objects.get(name="Order boxes")
    assert names(task) == {who.id}
    # They did not write it themselves, and that is said.
    assert "(written by the automation “Test”)" in IssueComment.objects.get(issue=task).comment_stripped


def test_nobody_started_what_starts_by_itself(desk, web):
    steps = node("n1", "task_created"), node("n2", "task_comment", text="Welcome", shown_as="starter")
    flow(desk.sara, web, *steps)
    task = make_task(web, by=desk.omar)
    settle()
    assert IssueComment.objects.get(issue=task).actor_id == AUTOMATION


def test_nobody_else_can_be_shown(desk, web):
    step = node("n2", "task_comment", item="WEB-1", text="Hello", shown_as=str(desk.mona.id))
    rule = draft(desk.sara, web, START, step)
    found = caller(desk.sara)("GET", f"{ROOT}{rule.id}/").json()["problems"]
    assert ("n2", "shown_as") in {(each["node"], each["field"]) for each in found}


def test_a_request_of_its_own_is_looked_after_by_its_owner(desk, web, staff):
    type = publish(
        desk.mona,
        desk.it,
        form=with_steps(approval("one", REQUESTERS_MANAGER)),
        resolvers=[entry(desk.omar)],
    )
    run = start(flow(desk.sara, web, START, ask(type)), desk.omar)
    assert run.status == "done", (run.error, run.steps.last().error_text)
    request = sent()
    assert (request.requester_id, request.submitted_by) == (AUTOMATION, desk.sara)
    # An automation has no manager. That of its owner answers.
    assert Assignment.objects.system("test").get(request=request).approver == staff["Lina"]
    shown = caller(desk.sara)("GET", f"requests/{request.pk}/").json()["pz"]
    assert shown["requester"] == {"id": str(AUTOMATION), "display_name": "Automation"}
    assert shown["submitted_by"] is None and shown["looked_after_by"]["display_name"] == "Sara"
    assert request.pk in [row.pk for row in Request.objects.visible_to(desk.sara.id)]
    mine = caller(desk.sara)("GET", "me/requests/").json()
    assert str(request.pk) in str(mine)
    told = Notification.objects.get(receiver=staff["Lina"], data__pz__open__id=str(request.pk))
    assert "Automation sent IT-" in told.data["pz"]["text"]
    assert caller(desk.sara)("POST", f"requests/{request.pk}/cancel/").status_code < 300


def test_a_request_can_be_for_whoever_started_it(desk, web):
    """Omar resolves laptops, so an automation of his may ask for others."""
    step = ask(desk.laptop, requester=["starter"])
    start(flow(desk.omar, web, START, step), desk.sara)
    request = sent()
    assert (request.requester, request.submitted_by) == (desk.sara, desk.omar)
    shown = caller(desk.sara)("GET", f"requests/{request.pk}/").json()["pz"]
    assert shown["submitted_by"]["display_name"] == "Automation"
    assert shown["looked_after_by"]["display_name"] == "Omar"
    told = Notification.objects.get(receiver=desk.sara, data__pz__kind="request.sent_for_you")
    assert told.data["pz"]["text"].startswith("Automation sent IT-")
    # Nobody has started this one.
    flow(desk.omar, web, node("n1", "task_created"), step)
    make_task(web, by=desk.sara)
    settle()
    assert sent().requester_id == AUTOMATION


def test_readers_see_its_name_in_their_language(desk, web, client):
    start(flow(desk.sara, web, START, *work(web)), desk.omar)
    Profile.objects.filter(user=desk.omar).update(language="ar")
    task = Issue.objects.get(name="Order boxes")
    rows = f"/api/workspaces/{task.workspace.slug}/projects/{web.id}/issues/{task.id}/history/"
    client.force_login(desk.omar)
    shown = client.get(rows).json()
    assert {row["actor_detail"]["display_name"] for row in shown} == {"الأتمتة"}
    assert {row["actor_detail"]["avatar_url"] for row in shown} == {automation_account.PICTURE}


def test_a_question_says_who_asks(desk, web):
    for shown, name in (({}, "Automation"), ({"shown_as": "owner"}, "Sara")):
        step = node("n2", "ask_approval", people=[person(desk.omar)], title="Boxes?", **shown)
        start(flow(desk.sara, web, START, step))
        row = Approval.objects.latest("created_at")
        found = caller(desk.omar)("GET", f"automation/approvals/{row.id}/").json()
        assert found["by"]["display_name"] == name


def test_it_is_no_person(desk, web, client):
    account = automation_account.account()
    assert account == automation_account.account() and account not in people.active()
    assert not account.has_usable_password() and authenticate(username=account.email, password="") is None
    client.force_login(account)
    assert client.get("/api/users/me/").status_code in (401, 403)
    rule = draft(desk.sara, web, START, node("n2", "task_assign", item="WEB-1", people=[person(account)]))
    found = caller(desk.sara)("GET", f"{ROOT}{rule.id}/").json()["problems"]
    assert ("n2", "people") in {(each["node"], each["field"]) for each in found}
    names = caller(desk.sara)("GET", f"automation/options/?project={web.id}").content.decode()
    assert str(AUTOMATION) not in names
    assert not User.objects.filter(pk=AUTOMATION, member_workspace__isnull=False).exists()
