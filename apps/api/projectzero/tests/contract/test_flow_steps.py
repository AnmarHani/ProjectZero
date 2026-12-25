# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""What the steps on tasks and people do, and what starts a flow on tasks."""

from datetime import date, timedelta

import pytest
from django.utils import timezone

from projectzero.auto import dates, engine
from projectzero.auto.flow import approvals, flows, run
from projectzero.auto.flow_models import Approval, FlowRun
from projectzero.auto.models import Rule
from projectzero.core import email_rules, notify
from projectzero.core.errors import Conflict, NotFound
from projectzero.core.job_models import Job
from projectzero.core.notify import ENTITY
from projectzero.core.notify_models import NotifyPref
from projectzero.items import item_values
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import roles
from projectzero.tests.flows import clock, done, flow, make_task, node, output, seen, settle, start  # noqa: F401
from projectzero.tests.give import ORG, give
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Issue, IssueAssignee, IssueComment, IssueRelation, IssueSubscriber, Label, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

MANAGE = ["project.read", "project.items.write", "project.automation.manage"]
START = node("n1", "manual")


@pytest.fixture
def sara(office):
    give(office.sara, MANAGE, {"project": office.web.id})
    return office.sara


def person(user):
    return {"person": str(user.id)}


def told(user, kind=None):
    rows = Notification.objects.filter(receiver=user)
    return [row.title for row in rows if kind in (None, row.data[ENTITY]["kind"])]


def test_a_new_task_goes_through_every_step(office, sara):
    Label.objects.create(project=office.web, name="Print")
    field = Field.objects.create(scope_type="project", project=office.web, type="number", name_en="Weight")
    nodes = (
        node("n1", "task_created"),
        node("n2", "task_assign", people=[person(office.lina)]),
        node("n3", "task_followers", people=[person(office.adam)]),
        node("n4", "task_status", status="group:started"),
        node(
            "n5",
            "task_update",
            changes=[
                {"key": "title", "value": "{{ trigger.task.title | upper }}"},
                {"key": "priority", "value": "urgent"},
                {"key": "target_date", "value": '{{ "2030-01-31" | add_days: 1 }}'},
                {"key": f"customproperty_{field.id}", "value": "{{ steps.n4.task.assignees | count | plus: 41 }}"},
            ],
        ),
        node("n6", "task_comment", text="{{ steps.n5.task.code }} for {{ steps.n5.task.assignees.name }}"),
    )
    flow(sara, office.web, *nodes)
    task = make_task(office.web, "Ship it", by=office.lina)
    settle()
    made = FlowRun.objects.get()
    assert (made.status, made.source, made.issue_id) == ("done", "event", task.id), made.error
    task.refresh_from_db()
    assert (task.name, task.priority, task.target_date) == ("SHIP IT", "urgent", date(2030, 2, 1))
    assert task.state == office.web.states["started"]
    assert output(made, "n5")["task"]["fields"] == {str(field.id): 42}
    assert IssueAssignee.objects.get(issue=task).assignee == office.lina
    assert IssueSubscriber.objects.filter(issue=task, subscriber=office.adam).exists()
    assert "WEB-1 for Lina" in IssueComment.objects.get(issue=task).comment_html
    given = made.input["task"]
    assert given["title"] == "Ship it" and given["creator"]["name"] == "Lina" and made.input["by"]["name"] == "Lina"


def test_creating_and_finding_tasks(office, sara):
    Label.objects.create(project=office.web, name="Print")
    first = make_task(office.web, "First", priority="high")
    make_task(office.web, "Second")
    make_task(office.finance, "Salaries", priority="high")
    nodes = (
        START,
        node("n2", "task_find", order="oldest"),
        node(
            "n3",
            "task_create",
            project=str(office.web.id),
            title="Third  of {{ steps.n2.count }}",
            text="First line\nSecond line",
            assignees=[person(office.lina)],
            status="group:started",
            priority="low",
            start_date="2030-01-01",
            due_date="2030-01-05",
            labels=["print"],
            parent="{{ steps.n2.tasks[0].id }}",
            link="{{ steps.n2.tasks[1] }}",
        ),
        node("n4", "task_comment", item="{{ steps.n3.task.id }}", text="Made"),
    )
    made = start(flow(sara, office.web, *nodes))
    assert made.status == "done", (made.error, made.steps.last().error_text)
    assert [each["title"] for each in output(made, "n2")["tasks"]] == ["First", "Second"]
    task = Issue.objects.get(project=office.web, parent=first)
    assert (task.name, task.priority, task.state.group) == ("Third of 2", "low", "started")
    assert output(made, "n3")["task"]["labels"] == ["Print"]
    assert output(made, "n3")["task"]["parent"]["title"] == "First"
    assert IssueComment.objects.get().issue == task


def test_a_step_reaches_only_its_place_and_what_the_run_made(office, sara):
    """Sara may write in Finance too. Her flow of Website still leaves the tasks there alone."""
    give(sara, "editor", {"project": office.finance.id})
    other = make_task(office.finance, "Salaries")
    comment = node("n2", "task_comment", item=str(other.id), text="Hi")
    assert start(flow(sara, office.web, START, comment)).error == "target_gone"
    nodes = (
        START,
        node("n2", "task_create", project=str(office.finance.id), title="New"),
        node("n3", "task_comment", item="{{ steps.n2.task.id }}", text="Hi"),
    )
    assert start(flow(sara, office.web, *nodes)).status == "done"
    assert [each.issue.name for each in IssueComment.objects.all()] == ["New"]


@pytest.mark.parametrize(
    "step, code",
    [
        (node("n2", "task_status", item="WEB-1", status="{{ trigger.by }}"), "unavailable"),
        (node("n2", "task_assign", item="WEB-1", people="{{ trigger.nothing }}"), "required"),
        (node("n2", "task_comment", item="{{ trigger.nothing }}", text="Hi"), "required"),
        (node("n2", "task_comment", item="FIN-1", text="Hi"), "target_gone"),
        (node("n2", "task_create", project="{{ trigger.by.id }}", title="New"), "unavailable"),
        (node("n2", "task_create", project="WEB", title="{{ trigger.nothing }}"), "unavailable"),
        (node("n2", "send_email", to="{{ trigger.by.name }}", subject="Hi", text="Hi"), "unavailable"),
        (node("n2", "wait", duration={"amount": "{{ trigger.by.name }}", "unit": "days"}), "not_a_number"),
    ],
)
def test_a_value_that_does_not_fit_fails_the_step(office, sara, step, code):
    make_task(office.web)
    make_task(office.finance)
    if step["params"].get("project") == "WEB":
        step["params"]["project"] = str(office.web.id)
        code = "required"
    made = start(flow(sara, office.web, START, step))
    assert (made.status, made.error) == ("failed", code)


def test_status_trigger_and_conditions(office, sara):
    condition = {"and": [{"priority__in": "high"}]}
    nodes = (
        node("n1", "task_status_changed", to=["group:completed"]),
        node("n2", "if", about="task", conditions=condition),
        node("n3", "task_comment", text="From {{ trigger.from.name }} to {{ trigger.to.name }}"),
    )
    flow(sara, office.web, *nodes, lines="n1 n2, n2:yes n3")
    important, other = (make_task(office.web, name, priority=name) for name in ("high", "low"))
    for task in (important, other):
        for state in ("started", "completed"):
            task.state = office.web.states[state]
            task.save()
            settle()
    assert FlowRun.objects.count() == 2
    comment = IssueComment.objects.get()
    assert comment.issue == important and "From In Progress to Done" in comment.comment_html


def test_field_trigger(office, sara):
    flow(sara, office.web, node("n1", "task_field_changed", key="priority"), node("n2", "task_comment", text="Hi"))
    task = make_task(office.web)
    task.name = "Other"
    task.save()
    settle()
    assert not FlowRun.objects.exists()
    task.priority = "high"
    task.save()
    settle()
    assert FlowRun.objects.get().input["key"] == "priority"


def test_date_trigger_runs_once_for_each_task_and_day(office, sara, clock):
    clock.move_to("2030-01-06 09:30:00")
    rule = flow(sara, office.web, node("n1", "task_date", days=-1), node("n2", "task_comment", text="Due"))
    due = make_task(office.web, target_date=date(2030, 1, 7))
    make_task(office.web, target_date=date(2030, 1, 6))
    make_task(office.web, state="completed", target_date=date(2030, 1, 7))
    make_task(office.finance, target_date=date(2030, 1, 7))
    Job.objects.all().delete()
    for _ in range(2):
        dates.sweep({})
        settle()
    assert [each.issue_id for each in FlowRun.objects.all()] == [due.id]
    # The date moved before the run began.
    clock.move_to("2030-01-08 09:30:00")
    late = make_task(office.web, target_date=date(2030, 1, 9))
    dates.sweep({})
    Issue.objects.filter(id=late.id).update(target_date=date(2030, 1, 20))
    settle()
    assert rule.flow_runs.count() == 1


def test_a_flow_starts_itself_only_while_something_changes(office, sara):
    nodes = node("n1", "task_field_changed", key="priority"), node("n2", "task_update", changes=PRIORITY)
    flow(sara, office.web, *nodes)
    task = make_task(office.web)
    task.priority = "high"
    task.save()
    settle()
    assert sorted(FlowRun.objects.values_list("depth", flat=True)) == [0, 1]


PRIORITY = [{"key": "priority", "value": "urgent"}]


def test_a_chain_that_never_ends_is_stopped(office, sara):
    """Each new task makes another."""
    nodes = node("n1", "task_created"), node("n2", "task_create", project=str(office.web.id), title="Again")
    rule = flow(sara, office.web, *nodes)
    make_task(office.web)
    settle()
    [stopped] = FlowRun.objects.filter(status="stopped")
    assert (stopped.error, stopped.depth, Issue.objects.count()) == ("chain_too_long", 10, 11)
    rule.refresh_from_db()
    assert rule.state == "on" and told(sara, "auto.chain_stopped")


def test_loops_that_start_each_other_are_stopped(office, sara, monkeypatch):
    """Each new task makes three. Only a few follow each other, and yet there would be thousands."""
    monkeypatch.setattr(engine, "MOST_IN_CHAIN", 5)
    nodes = (
        node("n1", "task_created"),
        node("n2", "for_each", list='{{ "1,2,3" | split: "," }}'),
        node("n3", "task_create", project=str(office.web.id), title="Again"),
    )
    rule = flow(sara, office.web, *nodes, lines="n1 n2, n2:each n3")
    make_task(office.web)
    settle()
    [stopped] = FlowRun.objects.filter(status="stopped")
    assert (stopped.error, stopped.depth) == ("chain_too_wide", 2)
    # The first run, the five that it led to, and what they made.
    assert FlowRun.objects.filter(status="done").count() == 6 and Issue.objects.count() == 1 + 6 * 3
    rule.refresh_from_db()
    assert rule.state == "on" and len(told(sara, "auto.chain_stopped")) == 1
    # Another change begins to count again.
    make_task(office.web)
    settle()
    assert FlowRun.objects.filter(status="done").count() == 12


def test_a_link_changes_only_what_the_author_may_change(office, sara):
    """Sara manages the automations of Finance and may not write there."""
    give(sara, ["org.settings.manage"], ORG)
    give(sara, ["project.read", "project.automation.manage"], {"project": office.finance.id})
    there, here = make_task(office.finance), make_task(office.web)
    for other, wanted in ((there, ("failed", "not_allowed")), (here, ("done", None))):
        new = node("n2", "task_create", project=str(office.web.id), title="New", link=str(other.id))
        made = start(flow(sara, None, START, new))
        assert (made.status, made.error) == wanted
        assert IssueRelation.objects.filter(issue=other).exists() == (made.status == "done")
    assert Issue.objects.filter(name="New").count() == 1


def test_a_step_that_is_off_has_made_nothing(office, sara):
    """What it passes on looks like a task of this run. Sara writes in Finance, and the flow is one of Website."""
    give(sara, "editor", {"project": office.finance.id})
    task = make_task(office.finance)
    forged = '{{ \'{"id": "%s"}\' | from_json }}' % task.id
    nodes = (
        node("n2", "set_values", rows=[{"name": "task", "value": forged}]),
        node("n3", "task_create", off=True),
        node("n4", "task_comment", item=str(task.id), text="Hi"),
    )
    made = start(flow(sara, office.web, START, *nodes))
    assert output(made, "n3") == {"task": {"id": str(task.id)}}
    assert (made.status, made.error) == ("failed", "target_gone") and not IssueComment.objects.exists()


def test_a_field_starts_nothing_for_those_who_no_longer_see_it(office, sara):
    field = Field.objects.create(scope_type="project", project=office.web, type="number", name_en="Salary")
    changed = node("n1", "task_field_changed", key=f"customproperty_{field.id}")
    rule = flow(sara, office.web, changed, node("n2", "stop"))
    task = make_task(office.web)
    item_values.write(sara, task.id, {str(field.id): "1"})
    settle()
    assert rule.flow_runs.count() == 1
    item_values.write(sara, task.id, {str(field.id): "2"})
    FieldRole.objects.create(field=field, role=roles.builtin("admin"), can_view=True)
    settle()
    assert rule.flow_runs.count() == 1


# Telling and asking.


def test_notify_reaches_only_those_who_may_open_the_task(office, sara):
    to = [person(office.lina), "assignees", "creator", person(office.vera)]
    nodes = node("n1", "task_created"), node("n2", "notify", to=to, title="News", text="About {{ trigger.task.code }}")
    flow(sara, office.web, *nodes)
    outsider = office.adam
    task = make_task(office.web, by=sara)
    IssueAssignee.objects.create(issue=task, assignee=outsider, project=office.web)
    settle()
    assert output(FlowRun.objects.get(), "n2") == {"told": 4}
    [notice] = Notification.objects.filter(receiver=office.lina)
    assert "News" in notice.title and "WEB-1" in notice.data[ENTITY]["text"]


def test_emails_go_out_one_by_one(office, sara, monkeypatch):
    NotifyPref.objects.create(user=office.adam, kind="auto.email", email=False)
    to = [person(office.lina), person(office.adam), "guest@example.org", "Guest@example.org"]
    rule = flow(
        sara,
        office.web,
        START,
        node("n2", "send_email", to=to, subject="Hi {{ trigger.by.name }}", text="One\n\nTwo", reply_to=[person(sara)]),
    )
    made = start(rule)
    assert output(made, "n2") == {"sent": 2}
    mails = [job.payload for job in Job.objects.filter(kind="core.email")]
    assert sorted(each["to"] for each in mails) == ["guest@example.org", office.lina.email]
    assert all(each["context"]["title"] == "Hi Sara" and each["reply_to"] == [sara.email] for each in mails)
    monkeypatch.setattr(email_rules, "state", lambda kind: email_rules.State.OFF)
    assert start(rule).error == "email_is_off"


def test_no_more_than_twenty_emails(office, sara):
    to = [f"guest{i}@example.org" for i in range(21)]
    made = start(flow(sara, office.web, START, node("n2", "send_email", to=to, subject="Hi", text="Hi")))
    assert made.error == "too_many" and not Job.objects.filter(kind="core.email").exists()


ASK = {"title": "Is it done?", "text": "Look at it"}
WAYS = "n1 n2, n2:approved n3, n2:rejected n4, n2:late n5"


def asking(office, sara, **more):
    people = [person(office.lina), person(office.adam)]
    kept = (node(f"n{i}", "set_values", rows=[{"name": "note", "value": "{{ steps.n2.note }}"}]) for i in (3, 4, 5))
    made = start(
        flow(sara, office.web, START, node("n2", "ask_approval", people=people, **ASK, **more), *kept, lines=WAYS)
    )
    assert made.status == "waiting"
    return made, Approval.objects.get(step__run=made)


def last(made):
    settle()
    made.refresh_from_db()
    return made.status, done(made)[-1][0]


def test_one_approval_is_enough(office, sara):
    made, question = asking(office, sara)
    [shown] = approvals.of(office.lina)
    assert (shown["title"], shown["by"]["display_name"], shown["closed"]) == ("Is it done?", "Automation", False)
    assert told(office.lina, "auto.approval") and not approvals.of(office.vera)
    for stranger in (office.vera, sara):
        with pytest.raises(NotFound):
            approvals.answer(stranger, question.id, {"approve": True})
    approvals.answer(office.lina, question.id, {"approve": True, "note": " Fine "})
    assert last(made) == ("done", "n3")
    assert output(made, "n3") == {"note": "Fine"} and output(made, "n2")["answers"][0]["by"]["name"] == "Lina"
    assert not approvals.of(office.adam)
    assert not Notification.objects.filter(receiver=office.adam, read_at=None).exists()
    with pytest.raises(Conflict):
        approvals.answer(office.adam, question.id, {"approve": False})


def test_all_must_approve_and_one_can_reject(office, sara):
    made, question = asking(office, sara, need="all")
    approvals.answer(office.lina, question.id, {"approve": True})
    assert last(made) == ("waiting", "n2") and not approvals.of(office.lina)
    approvals.answer(office.adam, question.id, {"approve": False, "note": "No"})
    assert last(made) == ("done", "n4") and output(made, "n4") == {"note": "No"}


def unread(user):
    """When their inbox is read: what asks them stays unread while the question is open."""
    notify.settle(user.id)
    return Notification.objects.filter(receiver=user, read_at=None).count()


def test_nobody_answers_in_time(office, sara, clock):
    made, question = asking(office, sara, days_to_answer=2)
    assert unread(office.lina) == 1
    clock.tick(timedelta(days=2, minutes=1))
    assert last(made) == ("done", "n5")
    question.refresh_from_db()
    assert question.closed_at and not approvals.of(office.lina) and unread(office.lina) == 0


def test_a_cancelled_run_asks_nobody(office, sara):
    made, question = asking(office, sara)
    run.cancel(made.id)
    assert not approvals.of(office.lina) and unread(office.lina) == 0
    with pytest.raises(Conflict):
        approvals.answer(office.lina, question.id, {"approve": True})


def test_inputs_are_checked(office, sara):
    from projectzero.core.errors import Invalid

    inputs = [
        {"key": "name", "label": "Name", "type": "text", "required": True},
        {"key": "day", "label": "Day", "type": "date"},
        {"key": "count", "label": "Count", "type": "number"},
        {"key": "sure", "label": "Sure", "type": "switch"},
    ]
    kept = node("n2", "set_values", rows=[{"name": "all", "value": "{{ trigger.inputs }}"}])
    rule = flow(sara, office.web, node("n1", "manual", inputs=inputs), kept)
    with pytest.raises(Invalid) as refused:
        start(rule, day="soon", count="many")
    assert refused.value.details == {"fields": {"name": "required", "day": "bad_date", "count": "not_a_number"}}
    made = start(rule, name="Sara", day="2030-01-31", count="2.0", sure=True, more="x")
    assert output(made, "n2")["all"] == {"name": "Sara", "day": "2030-01-31", "count": 2, "sure": True}


def test_two_triggers_and_the_same_steps(office, sara):
    nodes = node("n1", "task_created"), START | {"id": "n2"}, node("n3", "set_values", rows=[{"name": "a", "value": 1}])
    rule = flow(sara, office.web, *nodes, lines="n1 n3, n2 n3")
    make_task(office.web)
    settle()
    start(rule)
    assert sorted(FlowRun.objects.values_list("trigger_node", "status")) == [("n1", "done"), ("n2", "done")]
    assert Rule.objects.get().starts == ["manual", "task_created"]


def test_what_was_published_later_does_not_see_earlier_changes(office, sara):
    make_task(office.web)
    flow(sara, office.web, node("n1", "task_created"), node("n2", "task_comment", text="Hi"))
    Rule.objects.update(updated_at=timezone.now() + timedelta(minutes=1))
    settle()
    assert not FlowRun.objects.exists()


def test_a_new_name_waits_for_the_next_publishing(office, sara):
    """The name stands in the comment that Sara's flow writes in her name, and Lina may change it."""
    give(office.lina, MANAGE, {"project": office.web.id})
    rule = flow(sara, office.web, START, node("n2", "task_comment", item="WEB-1", text="Hi", shown_as="owner"))
    make_task(office.web)
    named = flows.save(office.lina, rule.id, seen(rule, name="Sara resigns"))
    assert (named["name"], named["changed"]) == ("Sara resigns", True)
    start(rule)
    assert "resigns" not in IssueComment.objects.get().comment_html
    assert not flows.publish(sara, rule.id, seen(rule))["changed"]
    start(Rule.objects.get())
    assert IssueComment.objects.filter(comment_html__contains="Sara resigns").count() == 1


def test_again(office, sara):
    rule = flow(sara, office.web, node("n1", "task_created"), node("n2", "task_comment", text="Hi"))
    task = make_task(office.web)
    settle()
    first = FlowRun.objects.get()
    second = flows.again(sara, first.id)
    settle()
    second.refresh_from_db()
    assert (second.status, second.issue_id, IssueComment.objects.count()) == ("done", task.id, 2)
    flows.set_state(sara, rule.id, "off")
    with pytest.raises(Conflict):
        flows.again(sara, first.id)
