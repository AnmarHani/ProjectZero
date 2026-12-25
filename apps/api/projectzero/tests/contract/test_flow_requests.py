# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""Flows of a department on its requests: what starts them, what they do, and what they never learn."""

from datetime import date

import pytest
from django.utils import timezone
from freezegun import freeze_time

from projectzero.auto import dates
from projectzero.auto.flow import flows
from projectzero.auto.flow_models import FlowRun
from projectzero.auto.models import Rule
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import changes, departments, roles
from projectzero.req import queues
from projectzero.req.models import Request
from projectzero.req.service import custom_fields, decide, lifecycle
from projectzero.tests.contract.test_rule_requests import approval_type
from projectzero.tests.desk import again, asked, caller, desk, publish, send, staff, write  # noqa: F401
from projectzero.tests.desk import person as entry
from projectzero.tests.flows import ROOT, done, draft, flow, graph, node, output, seen, settle, try_out
from projectzero.tests.give import ORG, give
from projectzero.tests.office import make_project
from plane.db.models import Issue, IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]


def person(user):
    return {"person": str(user.id)}


def runs(kind="request_submitted"):
    settle()
    return list(FlowRun.objects.order_by("started_at"))


def test_a_new_request_goes_through_every_step(desk, workspace):
    web = make_project(workspace, "Website", "WEB")
    give(desk.mona, "editor", {"project": web.id})
    nodes = (
        node("n1", "request_submitted", type=str(desk.laptop.id)),
        node("n2", "request_assign", people=[person(desk.omar)]),
        node("n3", "request_status", status="in_progress"),
        node("n4", "request_field", changes=[{"key": "priority", "value": "high"}]),
        node("n5", "task_create", project=str(web.id), title="{{ trigger.request.code }} {{ trigger.request.title }}"),
        node("n6", "request_note", text="See {{ steps.n5.task.code }}"),
    )
    flow(desk.mona, desk.it, *nodes)
    write(desk.sara, desk.laptop)
    assert not runs()
    request = send(desk.sara, desk.laptop, "For Huda", number="1850")
    [made] = runs()
    assert (made.status, made.issue_id) == ("done", request.pk), (made.error, made.steps.last().error_text)
    given = made.input["request"]
    assert (given["title"], given["requester"]["name"], given["state"]) == ("For Huda", "Sara", "open")
    assert 1850 in given["answers"].values() and given["type"]["id"] == str(desk.laptop.id)
    request = again(request)
    assert (request.status.standard, request.issue.priority) == ("in_progress", "high")
    assert output(made, "n4")["request"]["assignees"][0]["name"] == "Omar"
    code = queues.number(request.issue)
    assert Issue.objects.filter(project=web, name=f"{code} For Huda").exists()
    note = IssueComment.objects.get(issue=request.pk)
    assert "See WEB-1" in note.comment_html and note.access == "INTERNAL"


def test_another_type_or_status_starts_nothing(desk):
    other = publish(desk.mona, desk.it, name={"en": "Phone", "ar": "هاتف"}, resolvers=[entry(desk.omar)])
    flow(desk.mona, desk.it, node("n1", "request_submitted", type=str(other.id)), node("n2", "stop"))
    flow(desk.mona, desk.it, node("n1", "request_status_changed", to=["in_progress"]), node("n2", "stop"))
    request = send(desk.sara, desk.laptop)
    assert not runs()
    lifecycle.assign(desk.mona, request.pk, desk.omar.id)
    lifecycle.transition(desk.omar, request.pk, "waiting_for_requester")
    before = len(runs())
    lifecycle.transition(desk.omar, request.pk, "in_progress")
    assert len(runs()) == before + 1


@pytest.mark.parametrize("decision, kind", [("approve", "request_approved"), ("reject", "request_rejected")])
def test_decisions_start_flows_and_no_flow_decides(desk, staff, decision, kind):
    for wanted in ("request_approved", "request_rejected"):
        flow(desk.mona, desk.it, node("n1", wanted), node("n2", "set_values", rows=[{"name": "k", "value": wanted}]))
    # A step that would get around the approval fails.
    flow(desk.mona, desk.it, node("n1", "request_submitted"), node("n2", "request_status", status="in_progress"))
    request = send(desk.sara, approval_type(desk, staff))
    [early] = runs()
    assert early.status == "failed" and again(request).status.standard == "waiting_for_approval"
    decide.decide(staff["Huda"], asked(staff["Huda"], request).pk, decision, "Because")
    if decision == "approve" and len(runs()) == 1:
        decide.decide(staff["Adam"], asked(staff["Adam"], request, 2).pk, decision, "Because")
    assert output(runs()[-1], "n2") == {"k": kind} and len(runs()) == 2


def test_a_field_starts_nothing_for_those_who_no_longer_see_it(desk):
    field = Field.objects.create(scope_type="department", department=desk.it, type="number", name_en="Spend")
    changed = node("n1", "request_field_changed", key=f"customproperty_{field.id}")
    rule = flow(desk.mona, desk.it, changed, node("n2", "stop"))
    request = send(desk.sara, desk.laptop)
    settle()
    custom_fields.write(desk.mona, request.pk, str(field.id), "1")
    settle()
    assert rule.flow_runs.count() == 1
    custom_fields.write(desk.mona, request.pk, str(field.id), "2")
    FieldRole.objects.create(field=field, role=roles.builtin("admin"), can_view=True)
    settle()
    assert rule.flow_runs.count() == 1


def test_a_draft_does_not_silence_a_classic_rule(desk, workspace):
    """Another manager draws a step that names a project which Mona does not see."""
    trigger, action = {"kind": "field_changed", "key": "priority"}, {"kind": "comment", "text": "Hi"}
    of_mona = {"author": desk.mona, "department": desk.it, "state": "on"}
    rule = Rule.objects.create(**of_mona, name="Old", trigger=trigger, actions=[action])
    hidden = make_project(workspace, "Hidden", "HID")
    drawn = graph(node("n1", "manual"), node("n2", "task_create", project=str(hidden.id), title="x"))
    Rule.objects.update(graph=drawn, drafted_at=timezone.now())
    request = send(desk.sara, desk.laptop)
    settle()
    lifecycle.set_priority(desk.mona, request.pk, "high")
    settle()
    assert rule.runs.get().outcome == "done"
    # Reading and changing the flow still needs both.
    assert caller(desk.mona)("GET", f"{ROOT}{rule.id}/").status_code == 404


@freeze_time("2030-01-06 09:30:00")
def test_dates_of_requests(desk):
    flow(desk.mona, desk.it, node("n1", "request_date", days=0), node("n2", "request_note", text="Due"))
    due, _ = send(desk.sara, desk.laptop), send(desk.sara, desk.laptop)
    Issue.objects.filter(pk=due.pk).update(target_date=date(2030, 1, 6))
    for _ in range(2):
        dates.sweep({})
        settle()
    assert [each.issue_id for each in FlowRun.objects.all()] == [due.pk]


def test_a_flow_follows_only_requests_of_its_department(desk, workspace):
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="People", name_ar="الموارد البشرية")
    hr.refresh_from_db()
    give(desk.mona, "manager", {"department": hr.id})
    leave = publish(desk.mona, hr, resolvers=[entry(desk.omar)])
    flow(desk.mona, desk.it, node("n1", "request_submitted"), node("n2", "stop"))
    request = send(desk.sara, leave)
    assert not runs()
    # Mona manages both, and yet a flow of IT leaves the request of HR alone.
    code = queues.number(request.issue)
    manual = draft(desk.mona, desk.it, node("n1", "manual"), node("n2", "request_note", item=code, text="Hi"))
    assert try_out(desk.mona, manual, preview=False).error == "target_gone"


def test_tests_and_their_requests(desk, make_user):
    rule = draft(desk.mona, desk.it, node("n1", "request_submitted"), node("n2", "request_note", text="Hi"))
    draft_of_sara, request = write(desk.sara, desk.laptop), send(desk.sara, desk.laptop)
    settle()
    listed = flows.recent(desk.mona, rule, "n1")
    assert [each["id"] for each in listed] == [str(request.pk)]
    call = caller(desk.mona)
    reply = call("POST", f"{ROOT}{rule.id}/test/", seen(rule, trigger="n1", item=str(draft_of_sara.pk)))
    assert reply.status_code == 422
    made = try_out(desk.mona, rule, trigger="n1", item=str(request.pk))
    assert made.status == "done" and output(made, "n2")["request"]["id"] == str(request.pk)
    assert not IssueComment.objects.filter(issue=request.pk).exists()
    for stranger in (desk.sara, desk.omar, make_user("adam@example.com")):
        for path in ("", "runs/", "examples/?trigger=n1"):
            assert caller(stranger)("GET", f"{ROOT}{rule.id}/{path}").status_code in (403, 404)


def test_emergency_access_gives_a_flow_nothing(desk, make_user):
    """An admin may read any request for an hour. Their flow of the organization does not see it."""
    from projectzero.tests.give import lend

    adam = make_user("adam@example.com")
    give(adam, ["org.settings.manage"], ORG)
    flow(adam, None, node("n1", "request_submitted"), node("n2", "stop"))
    request = send(desk.sara, desk.laptop)
    lend(adam, request.pk)
    assert not runs() and Request.objects.visible_to(adam.id).filter(pk=request.pk).exists()


def test_a_classic_rule_of_a_department_as_a_flow(desk):
    open_ = str(queues.status(desk.it.id, "in_progress").id)
    rule = Rule.objects.create(
        author=desk.mona,
        department=desk.it,
        name="Old",
        state="on",
        trigger={"kind": "request_submitted", "type": None},
        actions=[
            {"kind": "assign", "user_ids": [str(desk.omar.id)]},
            {"kind": "set_status", "state_id": open_},
            {"kind": "set_field", "key": "priority", "value": "high"},
            {"kind": "comment", "text": "From {code}"},
        ],
    )
    shown = flows.show(rule, desk.mona)
    kinds = [each["kind"] for each in shown["graph"]["nodes"]]
    assert kinds == ["request_submitted", "request_assign", "request_status", "request_field", "request_note"]
    assert shown["problems"] == []
    flows.publish(desk.mona, rule.id, seen(rule))
    request = send(desk.sara, desk.laptop)
    [made] = runs()
    assert [row[2] for row in done(made)] == ["done"] * 4, made.error
    assert again(request).status.standard == "in_progress"
