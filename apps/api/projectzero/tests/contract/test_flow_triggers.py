# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""What starts a flow besides a change: the clock, another program, a comment. And where a flow of the organization
looks."""

import json
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.test import Client
from django.utils import timezone

from projectzero.auto.flow import flows, schedule, webhooks
from projectzero.auto.flow_models import FlowRun, Hook, Timer
from projectzero.auto.models import Rule
from projectzero.core import calendar, logs, org_settings
from projectzero.core.models import OrgSettings
from projectzero.org import changes, departments, placement
from projectzero.org.models import Folder, ProjectPlace
from projectzero.tests.desk import caller, desk, refusal, send  # noqa: F401
from projectzero.tests.flows import (  # noqa: F401
    ROOT,
    clock,
    draft,
    flow,
    make_task,
    node,
    output,
    seen,
    settle,
    try_out,
)
from projectzero.tests.give import ORG, give, take
from projectzero.tests.office import make_project, office  # noqa: F401
from plane.db.models import IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

MANAGE = ["project.read", "project.items.write", "project.automation.manage"]
STOP = node("n2", "stop")


@pytest.fixture
def sara(office):
    office.sara.grant = give(office.sara, MANAGE, {"project": office.web.id})
    return office.sara


# By the clock.


def times(repeat, now, count=3):
    found = []
    for _ in range(count):
        now = schedule.next_after(schedule.USUAL | repeat, now)
        found.append(now.astimezone(ZoneInfo(OrgSettings.get().timezone)).strftime("%Y-%m-%d %H:%M"))
    return found


@pytest.mark.parametrize(
    "repeat, wanted",
    [
        ({"every": "minutes", "step": 25}, ["2030-01-04 10:25", "2030-01-04 10:50", "2030-01-04 11:15"]),
        ({"every": "hour", "step": 10}, ["2030-01-04 20:00", "2030-01-05 00:00", "2030-01-05 10:00"]),
        ({"every": "day"}, ["2030-01-05 09:00", "2030-01-06 09:00", "2030-01-07 09:00"]),
        ({"every": "day", "time": "10:15"}, ["2030-01-04 10:15", "2030-01-05 10:15", "2030-01-06 10:15"]),
        ({"every": "day", "workdays_only": True}, ["2030-01-06 09:00", "2030-01-07 09:00", "2030-01-09 09:00"]),
        ({"weekdays": [0, 4]}, ["2030-01-07 09:00", "2030-01-11 09:00", "2030-01-14 09:00"]),
        ({"every": "month", "day": 31}, ["2030-01-31 09:00", "2030-02-28 09:00", "2030-03-31 09:00"]),
        # Friday and Saturday are free: February 1st 2030 is a Friday, March 1st too.
        (
            {"every": "month", "day": 1, "workdays_only": True},
            ["2030-02-03 09:00", "2030-03-03 09:00", "2030-04-01 09:00"],
        ),
    ],
)
def test_the_next_times(workspace, repeat, wanted):
    """A Friday in Riyadh. Sunday to Thursday are worked, and the 8th is a holiday."""
    OrgSettings.get()
    OrgSettings.objects.update(timezone="Asia/Riyadh")
    holiday = {"on": datetime(2030, 1, 8).date(), "name": {"en": "Holiday", "ar": "عطلة"}}
    calendar.update(workspace.owner, 6, [6, 0, 1, 2, 3], [holiday])
    now = datetime(2030, 1, 4, 10, 10, tzinfo=ZoneInfo("Asia/Riyadh"))
    assert times(repeat, now) == wanted


def test_every_second_week_and_every_third_month(workspace):
    OrgSettings.get()
    start = datetime(2030, 1, 1, tzinfo=ZoneInfo("UTC"))
    weeks = [datetime.fromisoformat(each) for each in times({"step": 2, "weekdays": [0, 2]}, start, 6)]
    assert {(b - a).days for a, b in zip(weeks[::2], weeks[2::2])} == {14}
    months = [each[:7] for each in times({"every": "month", "step": 3}, start, 4)]
    assert months in (
        ["2030-01", "2030-04", "2030-07", "2030-10"],
        ["2030-02", "2030-05", "2030-08", "2030-11"],
        ["2030-03", "2030-06", "2030-09", "2030-12"],
    )


def test_a_change_of_the_clock(workspace):
    """In Berlin the hour from 2 to 3 is missing on March 31st 2030."""
    OrgSettings.get()
    OrgSettings.objects.update(timezone="Europe/Berlin")
    now = datetime(2030, 3, 30, 12, tzinfo=ZoneInfo("Europe/Berlin"))
    assert times({"every": "day", "time": "09:00"}, now, 2) == ["2030-03-31 09:00", "2030-04-01 09:00"]
    found = times({"every": "day", "time": "02:30"}, now, 2)
    assert found[0].startswith("2030-03-31") and found[1] == "2030-04-01 02:30"
    assert len({each for each in times({"every": "hour"}, now, 40)}) == 40


@pytest.mark.parametrize(
    "repeat, field, code",
    [
        ({"every": "minutes", "step": 1}, "repeat.step", "out_of_range"),
        ({"every": "year"}, "repeat.every", "bad_value"),
        ({"every": "week", "weekdays": []}, "repeat.weekdays", "required"),
        ({"every": "week", "weekdays": [4], "workdays_only": True}, "repeat", "never_starts"),
        ({"every": "day", "time": "9"}, "repeat.time", "bad_time"),
        ([], "repeat", "required"),
    ],
)
def test_schedules_that_cannot_be(office, sara, repeat, field, code):
    rule = draft(sara, office.web, node("n1", "schedule", repeat=repeat), STOP)
    [problem] = flows.show(rule, sara)["problems"]
    assert (problem["node"], problem["field"], problem["code"]) == ("n1", field, code) and problem["message"]


DAILY = node("n1", "schedule", repeat={"every": "day", "time": "09:00"})
KEPT = node("n2", "set_values", rows=[{"name": "at", "value": "{{ trigger.now }}"}])


def test_a_schedule_runs_once_even_after_a_stop(office, sara, clock):
    rule = flow(sara, office.web, DAILY, KEPT)
    schedule.tick()
    assert not FlowRun.objects.exists()
    clock.move_to("2030-01-06 09:00:20")
    for _ in range(2):
        schedule.tick()
        settle()
    [made] = FlowRun.objects.all()
    assert (made.source, made.status, output(made, "n2")) == ("schedule", "done", {"at": "2030-01-06T09:00:20+00:00"})
    # The server was off for three days.
    clock.move_to("2030-01-09 15:00:00")
    for _ in range(2):
        schedule.tick()
        settle()
    assert FlowRun.objects.count() == 2
    assert Timer.objects.get(rule=rule).next_at == timezone.now().replace(day=10, hour=9)


def test_timers_follow_what_is_live(office, sara, clock):
    rule = flow(sara, office.web, DAILY, STOP)
    assert rule.timers.get().next_at.hour == 9
    org_settings.update(office.workspace.owner, {"timezone": "Asia/Riyadh"})
    assert rule.timers.get().next_at == timezone.now().replace(day=7, hour=6)
    flows.set_state(sara, rule.id, "paused")
    assert not rule.timers.exists()
    # What happened while it was off is not made up for.
    clock.move_to("2030-01-08 10:00:00")
    flows.set_state(sara, rule.id, "on")
    schedule.tick()
    assert not FlowRun.objects.exists() and rule.timers.get().next_at.day == 9
    # Ten failures turn a flow off without a word to its timers.
    Rule.objects.update(state="off")
    clock.move_to("2030-01-09 10:00:00")
    schedule.tick()
    assert not FlowRun.objects.exists() and not rule.timers.exists()


def test_a_schedule_that_has_no_day_any_more(office, sara, clock):
    """Fridays, in an organization that stops working on Fridays. January 11th is the next one."""
    owner = office.workspace.owner
    calendar.update(owner, 0, [0, 1, 2, 3, 4], [])
    fridays = {"every": "week", "weekdays": [4], "workdays_only": True}
    rule = flow(sara, office.web, node("n1", "schedule", repeat=fridays), STOP)
    assert rule.timers.get().next_at.day == 11
    calendar.update(owner, 6, [6, 0, 1, 2, 3], [])
    assert not rule.timers.exists()
    [problem] = flows.show(rule, sara)["problems"]
    assert (problem["node"], problem["field"], problem["code"]) == ("n1", "repeat", "never_starts")
    # It starts again by itself when there is a day again.
    calendar.update(owner, 0, [0, 1, 2, 3, 4], [])
    assert rule.timers.get().next_at.day == 11
    calendar.update(owner, 6, [6, 0, 1, 2, 3], [])
    flows.set_state(sara, rule.id, "off")
    reply = caller(sara)("POST", f"{ROOT}{rule.id}/state/", {"state": "on"})
    assert refusal(reply) == (400, "has_problems")
    assert reply.json()["details"]["problems"][0]["code"] == "never_starts"
    rule.refresh_from_db()
    assert rule.state == "off"


# From another program.


def hook(rule, user):
    return flows.show(Rule.objects.get(id=rule.id), user)["hooks"]


def post(address, body=b"", type="application/json", **headers):
    path = address[address.index("/api/") :]
    # A caller without a session, whose missing token must not matter.
    return Client(enforce_csrf_checks=True).generic("POST", path, body, content_type=type, headers=headers)


HOOK = node("n1", "webhook", answer="Thank you")
BODY = node("n2", "set_values", rows=[{"name": "all", "value": "{{ trigger }}"}])


def test_a_call_starts_the_flow(office, sara):
    rule = flow(sara, office.web, HOOK, BODY)
    address = hook(rule, sara)["n1"]
    sent = {"X-Event": "order", "X-Api-Key": "s3cret", "Cookie": "a=b", "Authorization": "s3cret"}
    reply = post(address + "?from=shop&tag=a&tag=b", json.dumps({"title": "Größe {{ trigger }}"}), **sent)
    assert reply.status_code == 202 and reply.json()["answer"] == "Thank you"
    settle()
    made = FlowRun.objects.get(id=reply.json()["run"])
    given = output(made, "n2")["all"]
    assert (made.source, given["body"]) == ("webhook", {"title": "Größe {{ trigger }}"})
    assert given["query"] == {"from": "shop", "tag": ["a", "b"]}
    assert given["headers"]["x-event"] == "order" and "s3cret" not in json.dumps(made.input)
    form = post(address, "title=Hi+there&n=1&n=2", "application/x-www-form-urlencoded")
    empty = post(address)
    bodies = [FlowRun.objects.get(id=each.json()["run"]).input["body"] for each in (form, empty)]
    assert bodies == [{"title": "Hi there", "n": ["1", "2"]}, {}]


def test_what_a_call_may_not_be(office, sara, monkeypatch):
    rule = flow(sara, office.web, HOOK, BODY)
    address = hook(rule, sara)["n1"]
    for body in (b"{", b"\xff\xfe\x00", b"NaN", b"[" * 100000):
        reply = post(address, body)
        assert (reply.status_code, reply.json()["code"]) == (422, "bad_body")
    assert post(address, json.dumps("x" * (256 * 1024 - 2))).status_code == 202
    assert post(address, json.dumps("x" * (256 * 1024 - 1))).status_code == 413
    assert Client().get(address[address.index("/api/") :]).status_code == 405
    monkeypatch.setattr(webhooks, "MOST_A_MINUTE", 2)
    assert post(address).status_code == 202 and post(address).status_code == 429
    FlowRun.objects.update(started_at=timezone.now() - timedelta(minutes=2))
    assert post(address).status_code == 202


def test_each_address_has_a_limit_of_its_own(office, sara, monkeypatch):
    one, other = (hook(flow(sara, office.web, HOOK, BODY), sara)["n1"] for _ in range(2))
    # More than all callers without a session have together elsewhere, from one place.
    assert {post(one).status_code for _ in range(35)} == {202}
    monkeypatch.setattr(webhooks, "MOST_A_MINUTE", 35)
    assert post(one).status_code == 429 and post(other).status_code == 202
    # The body of whoever may not call is not even looked at.
    assert post(one, b"{").status_code == 429
    assert post(one.replace(one.split("/")[-2], "x" * 43), b"{").status_code == 404


def test_the_address_stays_out_of_the_log(office, sara, caplog, monkeypatch):
    rule = flow(sara, office.web, HOOK, BODY)
    address = hook(rule, sara)["n1"]
    key, path = address.split("/")[-2], address[address.index("/api/") :]
    # Another test may have started the server, which keeps its log to itself.
    monkeypatch.setattr(logging.getLogger("uvicorn"), "propagate", True)
    for name in logs.LOGGERS:
        caplog.set_level("INFO", logger=name)
        monkeypatch.setattr(logging.getLogger(name), "disabled", False)
        monkeypatch.setattr(logging.getLogger(name), "propagate", True)
    post(address + "?a=b", b"{", **{"X-Original-Uri": path})
    post(address, **{"X-Original-Uri": path})
    logging.getLogger("uvicorn.access").info('%s - "%s %s HTTP/%s" %d', "10.0.0.1:1", "POST", path, "1.1", 202)
    kept = [f"{record.name}: {record.getMessage()} {vars(record)}" for record in caplog.records]
    for name in ("plane.api.request", "django.request", "uvicorn.access"):
        assert any(line.startswith(name) and "/automation/hooks/…" in line for line in kept), name
    assert not any(key in line for line in kept)
    # A proxy that passes the address on does not bring it into the run either.
    assert key not in json.dumps(FlowRun.objects.get().input)


def test_an_address_that_starts_nothing_says_nothing(office, sara):
    rule = draft(sara, office.web, HOOK, BODY)
    address = hook(rule, sara)["n1"]
    unknown = post(address.replace(address.split("/")[-2], "x" * 43))
    # A draft has its address already, so that the other program can be set up. It does not start anything yet.
    assert unknown.status_code == 404 and post(address).content == unknown.content
    flows.publish(sara, rule.id, seen(rule))
    assert post(address).status_code == 202
    flows.set_state(sara, rule.id, "off")
    assert post(address).content == unknown.content
    flows.set_state(sara, rule.id, "on")
    assert hook(rule, sara)["n1"] == address and post(address).status_code == 202
    # Removed from the draft it still works, and after publishing it is gone for good.
    shown = flows.show(Rule.objects.get(), sara)
    graph = {"nodes": [node("n1", "manual"), BODY], "edges": shown["graph"]["edges"]}
    flows.save(sara, rule.id, {"graph": graph, "updated_at": shown["updated_at"].isoformat()})
    assert post(address).status_code == 202
    flows.publish(sara, rule.id, seen(rule))
    assert post(address).content == unknown.content and not Hook.objects.exists()


def test_the_address_is_kept_secret(office, sara):
    rule = flow(sara, office.web, HOOK, BODY)
    key = hook(rule, sara)["n1"].split("/")[-2]
    row = Hook.objects.get()
    assert key not in (row.key, row.key_hash) and len(key) > 40
    for stranger in (office.lina, office.vera):
        reply = caller(stranger)("GET", f"automation/flows/{rule.id}/")
        assert reply.status_code in (403, 404) and key not in reply.content.decode()


def test_whoever_lost_the_right_is_not_called_for(office, sara):
    rule = flow(sara, office.web, HOOK, BODY)
    address = hook(rule, sara)["n1"]
    take(sara.grant)
    post(address)
    settle()
    made = FlowRun.objects.get()
    assert (made.status, made.error, made.steps.count()) == ("failed", "author_lost_access", 0)


def test_trying_a_webhook_out(office, sara):
    made = try_out(sara, draft(sara, office.web, HOOK, BODY), input={"title": "Hi"})
    assert output(made, "n2")["all"]["body"] == {"title": "Hi"}


# From a comment.


def comment(task, user, text, **more):
    return IssueComment.objects.create(
        issue=task, project=task.project, actor=user, comment_html=f"<p>{text}</p>", **more
    )


def test_a_comment_starts_the_flow(office, sara):
    nodes = node("n1", "task_commented"), node("n2", "task_comment", text="Re: {{ trigger.comment.text }}")
    rule = flow(sara, office.web, *nodes)
    everything = flow(sara, office.web, node("n1", "task_commented", by_people_only=False), STOP)
    task, elsewhere = make_task(office.web), make_task(office.finance)
    comment(task, office.lina, "Is it <b>done</b>?")
    comment(elsewhere, office.vera, "Salaries")
    settle()
    made = rule.flow_runs.get()
    assert made.input["comment"] == {"text": "Is it done?", "by": made.input["comment"]["by"]}
    assert made.input["comment"]["by"]["name"] == "Lina" and made.input["task"]["id"] == str(task.id)
    assert IssueComment.objects.filter(issue=task).count() == 2
    # The answer is a comment too, and only the second flow wants those.
    assert everything.flow_runs.count() == 2


def test_a_comment_that_is_gone_starts_nothing(office, sara):
    flow(sara, office.web, node("n1", "task_commented"), STOP)
    comment(make_task(office.web), office.lina, "Gone").delete()
    settle()
    assert not FlowRun.objects.exists()


# Where a flow of a department or of the organization looks.


@pytest.fixture
def tree(office):
    """Website is in a folder of Marketing. Finance is in no department."""
    with changes.change(office.workspace.owner) as ch:
        office.marketing = departments.create(ch, code="MKT", name_en="Marketing", name_ar="التسويق")
        office.folder = Folder.objects.create(department=office.marketing, name_en="Campaigns", name_ar="حملات")
        placement.put(ProjectPlace(project_id=office.web.id), office.marketing.id, office.folder)
    office.marketing.refresh_from_db()
    return office


def started(rule):
    settle()
    return [run.input["task"]["title"] for run in rule.flow_runs.order_by("started_at")]


def test_a_flow_of_the_organization_follows_what_its_author_manages(tree, sara):
    give(sara, ["org.settings.manage"], ORG)
    where = [
        ({"everywhere": True}, ["Web"]),
        ({"departments": [str(tree.marketing.id)]}, ["Web"]),
        ({"folders": [str(tree.folder.id)]}, ["Web"]),
        ({"projects": [str(tree.web.id)]}, ["Web"]),
    ]
    rules = [(flow(sara, None, node("n1", "task_created", where=there), STOP), found) for there, found in where]
    # Sara reads and writes in Finance and does not manage its automations.
    give(sara, "editor", {"project": tree.finance.id})
    make_task(tree.web, "Web")
    make_task(tree.finance, "Finance")
    for rule, found in rules:
        assert started(rule) == found, rule.live.graph["nodes"][0]
    for there in ({"projects": [str(tree.finance.id)]}, {"folders": []}, {"projects": ["x"]}, {"all": True}):
        [problem] = flows.show(draft(sara, None, node("n1", "task_created", where=there), STOP), sara)["problems"]
        assert problem["field"].startswith("where"), there


def test_a_flow_of_a_department_follows_its_projects(tree, sara):
    give(sara, "manager", {"department": tree.marketing.id})
    rule = flow(sara, tree.marketing, node("n1", "task_created"), node("n2", "task_comment", text="Hi"))
    other = make_project(tree.workspace, "Elsewhere", "ELS")
    give(sara, "manager", {"project": other.id})
    make_task(tree.web, "Web")
    make_task(other, "Elsewhere")
    assert started(rule) == ["Web"]
    assert IssueComment.objects.get().issue.project == tree.web


def test_a_flow_of_the_organization_follows_requests(desk, make_user):
    adam = make_user("adam@example.com")
    give(adam, ["org.settings.manage"], ORG)
    asked = node("n1", "request_submitted", where={"everywhere": True})
    rule = flow(adam, None, asked, node("n2", "request_note", text="Seen"))
    send(desk.sara, desk.laptop)
    settle()
    # Adam does not manage the department.
    assert not rule.flow_runs.exists()
    give(adam, "manager", {"department": desk.it.id})
    request = send(desk.sara, desk.laptop)
    settle()
    assert rule.flow_runs.get().issue_id == request.pk and rule.flow_runs.get().status == "done"
