# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

import ast
from pathlib import Path

import pytest

from projectzero.auto.actions import NOTICE
from projectzero.auto.models import Rule
from projectzero.core.permissions import DEPT_SETTINGS_MANAGE
from projectzero.items.field_models import Field
from projectzero.org import changes, departments
from projectzero.org.automation_account import ID as AUTOMATION
from projectzero.req import queues, service
from projectzero.req.models import Assignment, Decision, Request
from projectzero.tests.contract.test_rule_requests import RULES, approval_type, drain, rule_body, save_rule
from projectzero.tests.desk import (
    again,
    asked,
    both,
    caller,
    desk,  # noqa: F401
    publish,
    send,
    staff,  # noqa: F401
    write,
)
from projectzero.tests.give import give, take
from projectzero.tests.office import make_project
from plane.db.models import Issue, IssueActivity, IssueComment, IssueRelation, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

OPTIONS = "automation/options/"


def test_pending_approval_is_never_decided_by_a_rule(desk, staff):
    request_type = approval_type(desk, staff)
    call = caller(desk.mona)
    terminal = ("resolved", "closed", "cancelled", "rejected", "waiting_for_approval", "changes_requested", "draft")
    forbidden = [{"kind": "set_status", "state_id": str(queues.status(desk.it.id, state).id)} for state in terminal]
    forbidden += [{"kind": kind} for kind in ("approve", "reject", "skip", "cancel", "confirm", "close", "follow")]
    trigger = {"kind": "request_submitted", "type": str(request_type.id)}
    for action in forbidden:
        reply = call("POST", RULES, rule_body(desk.it, trigger, [action]))
        assert reply.status_code == 422, (action, reply.content)

    state_id = str(queues.status(desk.it.id, "open").id)
    rule = save_rule(
        desk,
        trigger,
        [{"kind": "comment", "text": "This note must roll back"}, {"kind": "set_status", "state_id": state_id}],
    )
    request = send(desk.sara, request_type)
    assignment = asked(staff["Huda"], request)
    drain()

    run = rule.runs.get()
    assert (run.outcome, run.error) == ("failed", "not_a_working_status")
    assert again(request).status.standard == "waiting_for_approval"
    assert asked(staff["Huda"], request).pk == assignment.pk
    assert asked(staff["Huda"], request).state == Assignment.State.WAITING
    assert not Decision.objects.of(request).exists()
    assert not IssueComment.objects.filter(issue_id=request.pk).exists()


def test_request_automation_cannot_import_the_decision_service():
    root = Path(__file__).resolve().parents[2]
    pending = ["projectzero.req.automation"]
    visited = set()
    assert (root / "req" / "automation.py").is_file()
    while pending:
        module = pending.pop()
        if module in visited or not module.startswith("projectzero.req"):
            continue
        assert module != "projectzero.req.service.decide"
        visited.add(module)
        path = root.joinpath(*module.split(".")[1:])
        source = path / "__init__.py" if path.is_dir() else path.with_suffix(".py")
        if not source.is_file():
            continue
        for node in ast.walk(ast.parse(source.read_text())):
            if isinstance(node, ast.Import):
                pending.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                pending.append(node.module)
                pending.extend(f"{node.module}.{alias.name}" for alias in node.names)


def test_rule_private_note_is_absent_for_requester_and_approver(desk, staff):
    request_type = approval_type(desk, staff)
    marker = "CANARY supplier quote"
    rule = save_rule(desk, {"kind": "request_submitted"}, [{"kind": "comment", "text": marker}])
    request = send(desk.sara, request_type)
    path = f"requests/{request.pk}/"

    def visible_comments(user):
        call = caller(user)
        shown = [call("GET", url) for url in (path, path + "comments/")]
        assert [response.status_code for response in shown] == [200, 200]
        return shown[0].json()["pz"]["comment_count"], shown[1].json()["results"]

    readers = (desk.sara, staff["Huda"])
    before = [visible_comments(user) for user in readers]
    drain()

    assert rule.runs.get().outcome == "done"
    assert [visible_comments(user) for user in readers] == before == [(0, []), (0, [])]
    count, [note] = visible_comments(desk.mona)
    assert count == 1
    assert (note["comment_stripped"], note["pz"]["private"], note["actor"]) == (marker, True, str(AUTOMATION))


def test_rule_notice_reaches_only_people_who_can_open_the_request(desk, staff):
    request_type = approval_type(desk, staff)
    marker = "Check the delivery window"
    rule = save_rule(
        desk,
        {"kind": "request_submitted"},
        [
            {
                "kind": "notify",
                "to": ["creator", {"person": str(staff["Huda"].id)}, {"person": str(staff["Adam"].id)}],
                "text": marker,
            }
        ],
    )
    request = send(desk.sara, request_type)
    drain()

    assert rule.runs.get().outcome == "done"
    notices = [
        row
        for row in Notification.objects.filter(entity_identifier=request.pk, entity_name="pz")
        if row.data["pz"]["kind"] == NOTICE
    ]
    assert {row.receiver_id for row in notices} == {desk.sara.id, staff["Huda"].id}
    assert len(notices) == 2
    assert all(row.data["pz"]["text"] == marker for row in notices)
    assert not Request.objects.visible_to(staff["Adam"].id).filter(pk=request.pk).exists()


def test_create_task_copies_only_the_number_and_rechecks_destination_access(desk, workspace):
    dest = make_project(workspace, "Purchasing", "BUY")
    dest_grant = give(desk.mona, "editor", {"project": dest.id})
    marker = "CANARY inaccessible order details"
    rule = save_rule(
        desk,
        {"kind": "request_submitted"},
        [
            {
                "kind": "create_task",
                "project_id": str(dest.id),
                "title": "Buy for {code}: {title}",
                "description": "See {code} about {title}.",
            }
        ],
    )
    draft = write(desk.sara, desk.laptop, title=marker + " title", text=marker + " answer")
    Issue.objects.filter(pk=draft.pk).update(description_html=f"<p>{marker} description</p>")
    request = service.submit(desk.sara, draft.pk)
    drain()

    assert rule.runs.get().outcome == "done"
    item = Issue.objects.get(project=dest)
    number = queues.number(request.issue)
    assert item.name == f"Buy for {number}: {{title}}"
    assert item.description_html == f"<p>See {number} about {{title}}.</p>"
    assert item.created_by_id == AUTOMATION
    activities = list(IssueActivity.objects.filter(issue=item).values())
    assert activities
    notifications = list(Notification.all_objects.filter(entity_identifier=item.id).values())
    assert marker not in str(
        [
            item.description_json,
            item.description_html,
            item.description_stripped,
            item.description_binary,
            activities,
            notifications,
        ]
    )
    assert not IssueRelation.objects.filter(issue_id=request.pk, related_issue=item).exists()
    assert not IssueRelation.objects.filter(issue=item, related_issue_id=request.pk).exists()

    take(dest_grant)
    other_request = send(desk.sara, desk.laptop)
    drain()
    assert rule.runs.get(issue_id=other_request.pk).error == "not_allowed"
    assert Issue.objects.filter(project=dest).count() == 1


def test_type_resolver_with_settings_access_cannot_run_on_another_type(desk):
    give(desk.omar, [DEPT_SETTINGS_MANAGE], {"department": desk.it.id})
    other_type = publish(desk.mona, desk.it, name=both("Order a phone"))
    rule = save_rule(desk, {"kind": "request_submitted"}, author=desk.omar)
    accessible = send(desk.sara, desk.laptop)
    hidden = send(desk.sara, other_type)
    drain()

    assert rule.runs.get(issue_id=accessible.pk).outcome == "done"
    assert IssueComment.objects.filter(issue_id=accessible.pk, actor=AUTOMATION).count() == 1
    assert not rule.runs.filter(issue_id=hidden.pk, outcome="done").exists()
    assert not IssueComment.objects.filter(issue_id=hidden.pk).exists()


def test_rule_options_and_history_follow_department_and_item_access(desk, workspace):
    with changes.change(workspace.owner) as change:
        elsewhere = departments.create(change, code="OPS", name_en="Other department")
    give(desk.mona, "manager", {"department": elsewhere.id})
    other_type = publish(desk.mona, elsewhere, name=both("Private operations type"))
    other_field = Field.objects.create(
        scope_type="department", department=elsewhere, type="date", name_en="Private operations date"
    )
    other = Rule.objects.create(
        department=elsewhere,
        author=desk.mona,
        name="Private operations rule",
        trigger={"kind": "request_submitted"},
        actions=[{"kind": "comment", "text": "Operations queue"}],
    )
    grant = give(desk.omar, [DEPT_SETTINGS_MANAGE], {"department": desk.it.id})
    second_type = publish(desk.mona, desk.it, name=both("Order a phone"))
    rule = save_rule(desk, {"kind": "request_submitted"})
    visible = send(desk.sara, desk.laptop)
    hidden = send(desk.sara, second_type)
    drain()

    call = caller(desk.omar)
    scope = f"?department={desk.it.id}"
    [listed] = call("GET", RULES + scope).json()["results"]
    assert listed["id"] == str(rule.id)
    assert listed["last_run"]["outcome"] == "done"
    assert {row["id"] for row in call("GET", RULES).json()["results"]} == {str(rule.id)}
    assert {row["id"] for row in call("GET", OPTIONS).json()["departments"]} == {str(desk.it.id)}

    options = call("GET", OPTIONS + scope).json()
    # The portal lists both forms. Only the resolver’s own request type grants access to submissions.
    assert {row["id"] for row in options["types"]} == {str(desk.laptop.id), str(second_type.id)}
    assert str(other_type.id) not in str(options)
    assert str(other_field.id) not in str(options)
    assert {row["group"] for row in options["states"]} == {"open", "in_progress", "waiting_for_requester"}
    assert {row["kind"] for row in options["actions"]} == {
        "assign",
        "set_status",
        "set_field",
        "comment",
        "notify",
        "create_task",
    }
    assert {
        "request_submitted",
        "request_approved",
        "request_rejected",
        "request_status_changed",
        "request_resolved",
        "request_reopened",
        "field_changed",
        "date_reached",
    } <= {row["kind"] for row in options["triggers"]}
    assert not {"created", "status_changed"} & {row["kind"] for row in options["triggers"]}

    history_url = f"{RULES}{rule.id}/runs/"
    history = call("GET", history_url).json()["results"]
    assert len(history) == 2
    items = [row["item"] for row in history if row["item"]]
    assert items == [{"id": str(visible.pk), "ref": queues.number(visible.issue)}]
    assert str(hidden.pk) not in str(history)
    assert queues.number(hidden.issue) not in str(history)
    assert call("GET", f"{RULES}{other.id}/runs/").status_code in (403, 404)
    assert call("GET", OPTIONS + f"?department={elsewhere.id}").status_code in (403, 404)

    take(grant)
    assert call("GET", RULES).json()["results"] == []
    assert call("GET", OPTIONS + scope).status_code in (403, 404)
    assert call("GET", history_url).status_code in (403, 404)
