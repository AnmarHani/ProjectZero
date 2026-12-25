# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""The step that sends a request: whose permissions count, what it answers, and what later steps make of it."""

import pytest

from projectzero.auto.flow_models import FlowRun
from projectzero.items import values
from projectzero.org import changes, departments
from projectzero.org.automation_account import ID as AUTOMATION
from projectzero.req import queues, types
from projectzero.req.models import Request
from projectzero.tests.desk import (  # noqa: F401
    QUESTIONS, answers, both, caller, desk, draft as form, field_ids, publish, question, send, staff,
)  # fmt: skip
from projectzero.tests.desk import person as entry
from projectzero.tests.flows import ROOT, draft, flow, make_task, node, output, settle, start, try_out
from projectzero.tests.give import EVERYONE, give
from projectzero.tests.office import make_project
from plane.db.models import Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]
MANAGE = ["project.read", "project.items.write", "project.automation.manage"]
START = node("n1", "manual")


@pytest.fixture
def web(desk, workspace):
    """Sara, who is nobody in IT, has a project whose automations she manages."""
    made = make_project(workspace, "Website", "WEB")
    give(desk.sara, MANAGE, {"project": made.id})
    return made


def person(user):
    return {"person": str(user.id)}


def ask(type, id="n2", title="Laptop", **given):
    given.setdefault("answers", answers(type))
    return node(id, "request_create", type=str(type.id), title=title, **given)


def sent():
    return Request.objects.system("test").order_by("created_at")


def problems(user, place, step):
    rule = draft(user, place, START, step)
    found = caller(user)("GET", f"{ROOT}{rule.id}/").json()["problems"]
    return [(each["field"], each["code"]) for each in found if each["node"] == step["id"]]


def test_a_project_asks_another_department(desk, web):
    """The answers come from the task, and later steps know the request although it is in no place of the flow."""
    ids = field_ids(desk.laptop)
    title = "{{ trigger.task.title }}"
    given = answers(desk.laptop, number="{{ trigger.task.parent | default: 5 }}", dropdown="15 inch") | {
        ids["text"]: "Model for {{ trigger.task.code }}",
        ids["date"]: "{{ trigger.task.due_date }}",
    }
    tell = {
        "to": [person(desk.sara)],
        "text": "Sent as {{ steps.n2.request.code }}",
        "item": "{{ steps.n2.request.id }}",
    }
    steps = (node("n1", "task_created"), ask(desk.laptop, title=title, answers=given), node("n3", "notify", **tell))
    flow(desk.sara, web, *steps)
    make_task(web, "Needs a laptop", by=desk.omar, target_date="2030-01-10")
    settle()
    run = FlowRun.objects.get()
    assert run.status == "done", (run.error, run.steps.last().error_text)
    request = sent().get()
    assert (request.requester_id, request.submitted_by, request.status.standard) == (AUTOMATION, desk.sara, "open")
    kept = values.read([request.pk])[request.pk]
    assert kept[ids["text"]] == "Model for WEB-1" and kept[ids["number"]] == "5"
    assert str(kept[ids["date"]]) == "2030-01-10" and kept[ids["checkbox"]] is True
    code = queues.number(request.issue)
    assert output(run, "n2")["request"]["code"] == code
    assert Notification.objects.filter(receiver=desk.sara, data__pz__open__id=str(request.pk)).exists()


def test_it_is_sent_for_somebody_else(desk, web, staff):
    """Omar resolves laptops, so he may send one for another person. Sara may not."""
    give(desk.omar, MANAGE, {"project": web.id})
    run = start(flow(desk.omar, web, START, ask(desk.laptop, requester=[person(desk.sara)])))
    assert run.status == "done", run.error
    assert (sent().get().requester, sent().get().submitted_by) == (desk.sara, desk.omar)
    assert problems(desk.sara, web, ask(desk.laptop, requester=[person(desk.omar)])) == [
        ("requester", "not_for_others")
    ]
    # Her own name is no other person.
    assert problems(desk.sara, web, ask(desk.laptop, requester=[person(desk.sara)])) == []
    # Who created a task is known only when it runs.
    assert problems(desk.sara, web, ask(desk.laptop, requester=["creator"])) == [("requester", "not_for_others")]
    several = ask(desk.laptop, requester=[person(desk.sara), person(desk.omar)])
    assert start(flow(desk.omar, web, START, several)).error == "one_requester"


def test_what_is_missing_is_said_before_it_runs(desk, web):
    ids = field_ids(desk.laptop)
    assert problems(desk.sara, web, ask(desk.laptop)) == []
    for given, found in (
        ({}, (f"answers.{ids['text']}", "required")),
        ({"text": "T14", "checkbox": False}, (f"answers.{ids['checkbox']}", "required")),
        ({"text": "T14", "checkbox": True, "number": "many"}, (f"answers.{ids['number']}", "bad_value")),
        ({"text": "T14", "checkbox": True, "dropdown": "17 inch"}, (f"answers.{ids['dropdown']}", "bad_value")),
    ):
        given = {ids[name]: value for name, value in given.items()}
        assert problems(desk.sara, web, ask(desk.laptop, answers=given)) == [found]
    publish(desk.mona, desk.it, name=both("Server"), requesters=[entry(desk.mona)])
    offered = caller(desk.sara)("GET", f"automation/catalogue/?project={web.id}").content.decode()
    assert "New laptop" in offered and "Server" not in offered
    asks = form(*QUESTIONS, question("file", both("Quote"), required=True))
    with_file = publish(desk.mona, desk.it, name=both("Purchase"), form=asks, requesters=(EVERYONE,))
    assert problems(desk.sara, web, ask(with_file)) == [("type", "needs_file")]


def test_who_may_not_send_it_does_not_see_the_flow(desk, web):
    """The flow says what the form asks. Sara manages the same automations, and knows nothing of this form."""
    give(desk.mona, MANAGE, {"project": web.id})
    closed = publish(desk.mona, desk.it, name=both("Server"), requesters=[entry(desk.mona)])
    rule = draft(desk.mona, web, START, ask(closed))
    assert caller(desk.mona)("GET", f"{ROOT}{rule.id}/").status_code == 200
    assert caller(desk.sara)("GET", f"{ROOT}{rule.id}/").status_code == 404
    # What she may ask for is no secret, also after the question was taken out of the form.
    rule = draft(desk.mona, web, START, ask(desk.laptop))
    with changes.change(desk.mona, "test") as ch:
        types.save_draft(ch, desk.laptop, form(*QUESTIONS[1:]))
        types.publish(ch, desk.laptop)
    assert caller(desk.sara)("GET", f"{ROOT}{rule.id}/").status_code == 200


def test_later_steps_work_on_a_request_of_another_department(desk, workspace):
    """Mona manages both departments. The flow belongs to HR, and the request it sends to IT."""
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="HR", name_ar="الموارد البشرية")
    hr.refresh_from_db()
    give(desk.mona, "manager", {"department": hr.id})
    hand_on = node("n3", "request_assign", item="{{ steps.n2.request.id }}", people=[person(desk.omar)])
    run = start(flow(desk.mona, hr, START, ask(desk.laptop), hand_on))
    assert run.status == "done", run.error
    assert output(run, "n3")["request"]["code"] == output(run, "n2")["request"]["code"]
    # Any other request of that department stays out of reach.
    other = send(desk.sara, desk.laptop)
    far = node("n2", "request_note", item=str(other.pk), text="x")
    assert start(flow(desk.mona, hr, START, far)).error == "target_gone"


def test_a_form_that_changed_since(desk, web):
    """A new question that must be answered stops the flow, and its author learns which. Nothing is left behind."""
    rule = flow(desk.sara, web, START, ask(desk.laptop))
    more = form(*QUESTIONS, question("email", both("Cost center", "مركز التكلفة"), required=True))
    with changes.change(desk.mona, "test") as ch:
        types.save_draft(ch, desk.laptop, more)
        types.publish(ch, desk.laptop)
    run = start(rule)
    assert (run.status, run.error) == ("failed", "answers_refused")
    assert "Cost center" in run.steps.get(node="n2").error_text and not sent().exists()


def test_a_test_sends_nothing(desk, web):
    rule = draft(desk.sara, web, START, ask(desk.laptop, title="Try"))
    run = try_out(desk.sara, rule)
    assert run.status == "done" and not sent().exists()
    told = output(run, "n2")["request"]
    assert (told["title"], told["id"], told["type"]["name"]) == ("Try", None, "New laptop")


def test_a_flow_that_answers_itself_ends(desk):
    flow(desk.mona, desk.it, node("n1", "request_submitted"), ask(desk.laptop))
    start(flow(desk.mona, desk.it, START, ask(desk.laptop)))
    assert 1 < sent().count() < 12
