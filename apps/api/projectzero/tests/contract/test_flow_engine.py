# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""The run of a flow: branches, loops, waiting, errors, limits and workers that die."""

from datetime import timedelta

import pytest
from django.db import OperationalError, connection
from django.utils import timezone
from freezegun import freeze_time

from projectzero.auto import health
from projectzero.auto.flow import check, flows, run, steps
from projectzero.auto.flow_models import FlowRun, Step, Version
from projectzero.auto.models import Rule
from projectzero.auto.retention import prune_runs
from projectzero.core import calendar, jobs
from projectzero.core.job_models import Job
from projectzero.tests.flows import clock, done, draft, flow, make_task, node, output, seen, settle, start, try_out  # noqa: F401
from projectzero.tests.give import give, take
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Issue, IssueComment, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations")]

MANAGE = ["project.read", "project.items.write", "project.automation.manage"]
START = node("n1", "manual")
ASKED = node("n1", "manual", inputs=[{"key": "list", "label": "List", "type": "text", "required": False}])


@pytest.fixture
def sara(office):
    office.sara.grant = give(office.sara, MANAGE, {"project": office.web.id})
    return office.sara


@pytest.fixture
def outside():
    """A step that calls something outside. `calls` holds what it was called with, `says` what comes next."""
    calls, says = [], []

    @steps.register(
        "test_call",
        "web",
        icon="globe",
        effect=steps.OUTSIDE,
        fields=(steps.Field("text", "text", templated=True),),
    )
    def call(ctx, params):
        calls.append((params["text"], connection.in_atomic_block))
        answer = says.pop(0) if says else {"answer": len(calls)}
        if isinstance(answer, BaseException):
            raise answer
        return answer

    call.calls, call.says = calls, says
    yield call
    steps.KINDS.pop("test_call")


def values(id, text, **more):
    return node(id, "set_values", rows=[{"name": "v", "value": text}], **more)


def loop(id, list="{{ trigger.inputs.list }}", **more):
    return node(id, "for_each", list=list, **more)


def split(id, text, **more):
    """`["a", "b"]` out of "a,b"."""
    return values(id, '{{ "%s" | split: "," }}' % text, **more)


def test_one_step_after_the_other(office, sara):
    rule = flow(sara, office.web, START, values("n2", "a"), values("n3", "{{ steps.n2.v }}b"))
    made = start(rule)
    assert (made.status, made.error, made.tokens, made.steps_used) == ("done", None, [], 2)
    assert done(made) == [("n2", "", "done", "next"), ("n3", "", "done", "next")]
    assert output(made, "n3") == {"v": "ab"}
    assert made.steps.get(node="n3").input == {"rows": [{"name": "v", "value": "ab"}]}


def compare(id, left, op="is", right="yes", kind="if", **more):
    return node(id, kind, compare={"all": [{"left": left, "op": op, "right": right}]}, **more)


def test_branches_that_meet_go_on_once(office, sara):
    """n2 has a long and a short way to n5."""
    nodes = START, values("n2", "a"), values("n3", "b"), values("n4", "c"), values("n5", "{{ steps.n4.v }}")
    made = start(flow(sara, office.web, *nodes, lines="n1 n2, n2 n5, n2 n3, n3 n4, n4 n5"))
    assert [row[0] for row in done(made)] == ["n2", "n3", "n4", "n5"]
    assert output(made, "n5") == {"v": "c"}


def test_only_the_branch_that_fits_runs(office, sara):
    nodes = START, compare("n2", "yes"), values("n3", "yes"), values("n4", "no"), values("n5", "{{ steps.n4.v }}!")
    made = start(flow(sara, office.web, *nodes, lines="n1 n2, n2:yes n3, n2:no n4, n3 n5, n4 n5"))
    assert [(id, port) for id, _, _, port in done(made)] == [("n2", "yes"), ("n3", "next"), ("n5", "next")]
    # What did not run is empty.
    assert output(made, "n5") == {"v": "!"}


def test_a_branch_ends_quietly(office, sara):
    nodes = START, compare("n2", "no", kind="only_if"), values("n3", "a"), values("n4", "b")
    made = start(flow(sara, office.web, *nodes, lines="n1 n2, n2 n3, n1 n4"))
    assert made.status == "done" and {row[0] for row in done(made)} == {"n2", "n4"}


def test_switch_takes_the_first_case_that_fits(office, sara):
    cases = [{"key": "low", "is": "1"}, {"key": "high", "is": 2}, {"key": "again", "is": "2"}]
    for value, wanted in (("2.0", "n3"), ("7", "n4")):
        nodes = START, node("n2", "switch", value=value, cases=cases), values("n3", "a"), values("n4", "b")
        made = start(flow(sara, office.web, *nodes, lines="n1 n2, n2:high n3, n2:else n4"))
        assert done(made)[-1][0] == wanted


def test_a_loop_goes_through_its_list_in_order(office, sara):
    nodes = (
        START,
        split("n2", "a,b,c"),
        loop("n3", "{{ steps.n2.v }}"),
        values("n4", "{{ loop.item }}{{ loop.number }}/{{ loop.count }}"),
        values("n5", "{{ steps.n3.results.v }}"),
    )
    made = start(flow(sara, office.web, *nodes, lines="n1 n2, n2 n3, n3:each n4, n3:done n5"))
    assert [row[:2] for row in done(made)] == [
        ("n2", ""), ("n3", ""), ("n4", "n3:0"), ("n4", "n3:1"), ("n4", "n3:2"), ("n5", ""),
    ]  # fmt: skip
    assert output(made, "n5") == {"v": ["a1/3", "b2/3", "c3/3"]}
    assert output(made, "n3") == {"count": 3, "results": [{"v": "a1/3"}, {"v": "b2/3"}, {"v": "c3/3"}]}


def test_loops_in_loops(office, sara):
    nodes = (
        START,
        split("n2", "a b,c"),
        loop("n3", "{{ steps.n2.v }}"),
        loop("n4", '{{ loop.item | split: " " }}'),
        # Both turns can be read: the inner one as `loop`, the outer one by its step.
        values("n5", "{{ steps.n3.item }}:{{ loop.item }}"),
        values("n6", "{{ steps.n4.results.v }}"),
        values("n7", "{{ steps.n3.results.v }}"),
    )
    made = start(flow(sara, office.web, *nodes, lines="n1 n2, n2 n3, n3:each n4, n4:each n5, n4:done n6, n3:done n7"))
    assert made.status == "done"
    assert [row[1] for row in done(made) if row[0] == "n5"] == ["n3:0/n4:0", "n3:0/n4:1", "n3:1/n4:0"]
    assert output(made, "n7") == {"v": [["a b:a", "a b:b"], ["c:c"]]}


def test_branches_meet_inside_a_loop_and_an_empty_list_is_no_turn(office, sara):
    nodes = (
        START,
        split("n2", "a,b"),
        loop("n3", "{{ steps.n2.v }}"),
        compare("n4", "{{ loop.item }}", right="a"),
        values("n5", "yes"),
        values("n6", "{{ steps.n5.v }}"),
        loop("n7", "{{ steps.n2.nothing }}"),
        values("n8", "never"),
        values("n9", "end"),
    )
    lines = "n1 n2, n2 n3, n3:each n4, n4:yes n5, n4:no n6, n5 n6, n3:done n7, n7:each n8, n7:done n9"
    made = start(flow(sara, office.web, *nodes, lines=lines))
    # The second turn does not read what the first one gave.
    assert [output(made, "n6", f"n3:{turn}") for turn in (0, 1)] == [{"v": "yes"}, {"v": None}]
    assert output(made, "n7") == {"count": 0, "results": []}
    assert done(made)[-1][0] == "n9" and not made.steps.filter(node="n8").exists()


def test_what_is_no_list_and_what_is_too_long(office, sara):
    long = '{{ "%s" | split: "," }}' % ",".join("x" * 201)
    for text, code in (("abc", "not_a_list"), (long, "too_many_items")):
        made = start(flow(sara, office.web, START, loop("n2", text)))
        assert (made.status, made.error) == ("failed", code)


def test_a_run_has_a_limit_of_steps(office, sara, monkeypatch):
    monkeypatch.setattr(run, "MOST_STEPS", 5)
    made = start(flow(sara, office.web, START, *(values(f"n{i}", "a") for i in range(2, 9))))
    assert (made.status, made.error, made.steps.count()) == ("failed", "too_many_steps_run", 5)


def test_waiting_takes_no_worker(office, sara, clock):
    nodes = START, node("n2", "wait", mode="duration", duration={"amount": 2, "unit": "hours"}), values("n3", "a")
    made = start(flow(sara, office.web, *nodes))
    assert (made.status, made.due_at) == ("waiting", timezone.now() + timedelta(hours=2))
    assert not run_tick_is_busy()
    clock.tick(timedelta(hours=2, seconds=1))
    settle()
    made.refresh_from_db()
    assert made.status == "done" and output(made, "n2") == {"until": "2030-01-06T10:00:00+00:00"}


def run_tick_is_busy():
    return Job.objects.filter(kind=run.JOB, state=Job.State.QUEUED, run_at__lte=timezone.now()).exists()


@freeze_time("2030-01-04 08:00:00")
def test_when_a_wait_ends(office, sara):
    """A Friday, and the week goes from Monday to Friday."""
    calendar.update(office.workspace.owner, 0, [0, 1, 2, 3, 4], [])
    for params, wanted in (
        ({"mode": "time", "time": "09:30"}, "2030-01-04T09:30"),
        ({"mode": "time", "time": "07:30"}, "2030-01-07T07:30"),
        ({"mode": "time", "time": "07:30", "workdays_only": False}, "2030-01-05T07:30"),
        ({"mode": "date", "date": "2030-01-20", "time": "10:00"}, "2030-01-20T10:00"),
        ({"mode": "date", "date": "2029-01-20"}, "2030-01-04T08:00"),
    ):
        made = start(flow(sara, office.web, START, node("n2", "wait", **params)))
        assert output(made, "n2") == {"until": f"{wanted}:00+00:00"}, params
    made = start(flow(sara, office.web, START, node("n2", "wait", mode="date", date="2030-03-20")))
    assert (made.status, made.error) == ("failed", "wait_too_long")


@pytest.mark.parametrize("on_error, status, last", [("stop", "failed", "n2"), ("continue", "done", "n3")])
def test_a_step_that_fails(office, sara, on_error, status, last):
    nodes = START, node("n2", "task_comment", item="WEB-999", text="Hi", on_error=on_error), values("n3", "a")
    made = start(flow(sara, office.web, *nodes))
    assert (made.status, done(made)[-1][0]) == (status, last)
    assert made.steps.get(node="n2").error == "target_gone"
    assert Rule.objects.get().consecutive_failures == (status == "failed")


def test_the_way_out_for_errors(office, sara):
    nodes = (
        START,
        node("n2", "task_comment", item="WEB-999", text="Hi", on_error="path"),
        values("n3", "never"),
        values("n4", "{{ steps.n2.code }}: {{ steps.n2.message }}"),
    )
    made = start(flow(sara, office.web, *nodes, lines="n1 n2, n2 n3, n2:error n4"))
    assert made.status == "done" and [row[0] for row in done(made)] == ["n2", "n4"]
    assert output(made, "n4")["v"].startswith("target_gone: The task or request no longer exists")


def test_a_failed_step_leaves_nothing_behind(office, sara, monkeypatch):
    """Its changes and its row are saved together."""
    task = make_task(office.web)
    from projectzero.auto.flow import tasks

    monkeypatch.setattr(tasks, "_answer", lambda ctx, id: 1 / 0)
    made = start(flow(sara, office.web, START, node("n2", "task_comment", item=str(task.id), text="Hi")))
    assert (made.status, made.error) == ("failed", "run_failed") and not IssueComment.objects.exists()


SECRET = "PRIVATE words"


def broken(*_, **__):
    raise RuntimeError(SECRET)


def broken_sql(*_, **__):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1/0")


@pytest.mark.parametrize("breaks", [broken, broken_sql])
def test_a_setting_that_breaks_fails_its_step(office, sara, monkeypatch, caplog, breaks):
    nodes = START, values("n2", "a", on_error="path"), values("n3", "never"), values("n4", "a")
    rule = flow(sara, office.web, *nodes, lines="n1 n2, n2 n3, n2:error n4")
    finished = check.finished
    monkeypatch.setattr(
        check, "finished", lambda s, node, *a: (breaks if node["id"] == "n2" else finished)(s, node, *a)
    )
    made = start(rule)
    assert made.status == "done" and [row[0] for row in done(made)] == ["n2", "n4"]
    assert made.steps.get(node="n2").error == "run_failed"
    # Whoever runs the server learns where it broke, and not what people wrote.
    assert breaks.__name__ in caplog.text and SECRET not in caplog.text


@pytest.mark.parametrize("breaks", [broken, broken_sql])
def test_a_run_that_cannot_go_on_ends(office, sara, monkeypatch, breaks):
    rule = flow(sara, office.web, START, values("n2", "a"))
    with monkeypatch.context() as changed:
        changed.setattr(run._Walk, "load", breaks)
        early = start(rule)
        changed.undo()
        changed.setattr(run._Walk, "_follow", breaks)
        late = start(rule)
    for made in (early, late):
        assert (made.status, made.error, made.tokens) == ("failed", "run_failed", [])
    assert start(rule).status == "done"


def test_what_a_step_gives_must_fit_into_the_database(office, sara, outside):
    outside.says.append({"in": object()})
    made = start(flow(sara, office.web, START, node("n2", "test_call"), values("n3", "a")))
    assert (made.status, made.error, len(outside.calls)) == ("failed", "run_failed", 1)


def test_a_step_that_is_off_lets_everything_through(office, sara):
    nodes = START, values("n2", "a"), node("n3", "task_comment", off=True), values("n4", "{{ steps.n3.v }}")
    made = start(flow(sara, office.web, *nodes))
    assert made.status == "done" and output(made, "n4") == {"v": "a"} and not IssueComment.objects.exists()


def test_stop_ends_the_whole_run(office, sara):
    nodes = START, node("n2", "stop", outcome="failed", message="Not {{ trigger.by.name }}"), values("n3", "a")
    wait = node("n4", "wait", mode="duration", duration={"amount": 1, "unit": "days"})
    made = start(flow(sara, office.web, *nodes, wait, lines="n1 n4, n1 n2, n1 n3"))
    assert (made.status, made.error) == ("failed", "stopped_here")
    assert output(made, "n2") == {"message": "Not Sara"} and not made.steps.filter(finished_at=None).exists()


# Steps that call something outside.


def test_a_call_is_made_outside_of_a_transaction_of_the_run(office, sara, outside):
    before = connection.savepoint_ids[:]
    seen = []
    outside.says.append({"in": 1})
    rule = flow(sara, office.web, START, node("n2", "test_call", text="{{ trigger.by.name }}"), values("n3", "a"))
    original = steps.KINDS["test_call"].run

    def call(ctx, params):
        # The row and the token are already saved: whoever looks now sees a step at work.
        row = Step.objects.get(node="n2")
        seen.append((row.status, ctx.run.tokens[0]["calling"], connection.savepoint_ids[:] == before))
        return original(ctx, params)

    steps.KINDS["test_call"].run = call
    made = start(rule)
    assert seen == [("running", True, True)] and outside.calls[0][0] == "Sara"
    assert made.status == "done" and output(made, "n2") == {"in": 1}


def test_a_call_is_tried_again(office, sara, outside, clock):
    outside.says += [steps.Failed("run_failed", "Answer 500"), OperationalError(), {"answer": "ok"}]
    rule = flow(sara, office.web, START, node("n2", "test_call", retry={"times": 2, "seconds": 30}), values("n3", "a"))
    made = start(rule)
    assert (made.status, made.due_at) == ("waiting", timezone.now() + timedelta(seconds=30))
    for _ in range(2):
        clock.tick(31)
        settle()
    made.refresh_from_db()
    rows = [(row.attempt, row.status, row.error_text) for row in made.steps.filter(node="n2").order_by("attempt")]
    assert rows == [(0, "failed", "Answer 500"), (1, "failed", ""), (2, "done", "")]
    assert made.status == "done" and output(made, "n2") == {"answer": "ok"}


def test_a_call_that_was_cut_off_is_never_made_again(office, sara, outside):
    outside.says.append(KeyboardInterrupt())  # The worker dies.
    rule = flow(sara, office.web, START, node("n2", "test_call", retry={"times": 3}))
    with pytest.raises(KeyboardInterrupt):
        start(rule)
    made = FlowRun.objects.get()
    assert (made.status, made.tokens[0]["calling"]) == ("running", True)
    FlowRun.objects.update(updated_at=timezone.now() - timedelta(minutes=21))
    Job.objects.filter(kind=run.JOB).delete()
    run.sweep()
    settle()
    made.refresh_from_db()
    assert (made.status, made.error, len(outside.calls)) == ("failed", "interrupted", 1)


def test_a_worker_that_died_between_two_steps(office, sara, monkeypatch):
    task = make_task(office.web)
    comment = node("n2", "task_comment", item=str(task.id), text="Once")
    rule = flow(sara, office.web, START, comment, node("n3", "task_comment", item=str(task.id), text="Twice"))
    made = flows.start(sara, rule.id, {})
    assert run._go_on(made.id) and run._go_on(made.id)
    Job.objects.filter(kind=run.JOB).delete()
    run.sweep()
    assert not run_tick_is_busy()
    FlowRun.objects.update(updated_at=timezone.now() - timedelta(hours=1))
    run.sweep()
    settle()
    made.refresh_from_db()
    assert made.status == "done" and IssueComment.objects.count() == 2


def test_only_one_worker_has_a_run(office, sara, monkeypatch):
    rule = flow(sara, office.web, START, values("n2", "a"))
    made = flows.start(sara, rule.id, {})
    monkeypatch.setattr(run, "_alone", lambda run_id: _nobody())
    run.work({"run": str(made.id)})
    made.refresh_from_db()
    assert made.status == "waiting" and Job.objects.filter(kind=run.JOB, state="queued").exists()


class _nobody:
    def __enter__(self):
        return False

    def __exit__(self, *_):
        pass


def test_long_work_leaves_room_for_other_jobs(office, sara, monkeypatch):
    monkeypatch.setattr(run, "WORK_SECONDS", -1)
    rule = flow(sara, office.web, START, values("n2", "a"), values("n3", "a"))
    made = flows.start(sara, rule.id, {})
    jobs.run_local_batch((run.JOB,), 1)
    made.refresh_from_db()
    assert made.is_open and run_tick_is_busy()
    settle()
    made.refresh_from_db()
    assert made.status == "done"


# Stopping, repeating, waiting in line.


def waiting_flow(office, sara, *more):
    wait = node("n2", "wait", mode="duration", duration={"amount": 1, "unit": "days"})
    return flow(sara, office.web, START, wait, *more)


def test_cancelling(office, sara):
    made = start(waiting_flow(office, sara, values("n3", "a")))
    assert run.cancel(made.id) and not run.cancel(made.id)
    made.refresh_from_db()
    assert (made.status, made.tokens, made.steps.get().error) == ("cancelled", [], "cancelled")
    settle()
    assert Rule.objects.get().consecutive_failures == 0


def test_no_more_than_twenty_at_once(office, sara, monkeypatch):
    monkeypatch.setattr(run, "MOST_AT_ONCE", 1)
    rule = flow(sara, office.web, START, values("n2", "a"))
    busy = flows.start(sara, rule.id, {})
    FlowRun.objects.filter(id=busy.id).update(status="running", tokens=[{"node": "n2", "path": ""}], input={})
    Job.objects.filter(kind=run.JOB).delete()
    late = start(rule)
    assert (late.status, late.tokens) == ("waiting", [])
    run.wake(busy.id)
    settle()
    late.refresh_from_db()
    assert late.status == "done"


def test_a_flow_that_is_off_starts_nothing_and_finishes_what_it_began(office, sara):
    rule = waiting_flow(office, sara, values("n3", "a"))
    begun, new = start(rule), flows.start(sara, rule.id, {})
    flows.set_state(sara, rule.id, "off")
    FlowRun.objects.filter(id=begun.id).update(tokens=[{**begun.tokens[0], "due": timezone.now().isoformat()}])
    run.wake(begun.id)
    settle()
    assert [FlowRun.objects.get(id=each.id).status for each in (begun, new)] == ["done", "cancelled"]


def test_a_run_keeps_the_version_it_began_with(office, sara):
    rule = waiting_flow(office, sara, values("n3", "old"))
    begun = start(rule)
    shown = flows.show(Rule.objects.get(), sara)
    shown["graph"]["nodes"][2]["params"]["rows"][0]["value"] = "new"
    flows.save(sara, rule.id, {"graph": shown["graph"], "updated_at": shown["updated_at"].isoformat()})
    flows.publish(sara, rule.id, seen(rule))
    FlowRun.objects.filter(id=begun.id).update(tokens=[{**begun.tokens[0], "due": timezone.now().isoformat()}])
    run.wake(begun.id)
    settle()
    assert output(begun, "n3") == {"v": "old"} and Rule.objects.get().live.number == 2


def test_whoever_lost_the_right_runs_nothing_more(office, sara):
    rule = waiting_flow(office, sara, values("n3", "a"))
    made = start(rule)
    FlowRun.objects.filter(id=made.id).update(tokens=[{**made.tokens[0], "due": timezone.now().isoformat()}])
    take(sara.grant)
    run.wake(made.id)
    settle()
    made.refresh_from_db()
    assert (made.status, made.error) == ("failed", "author_lost_access")
    assert not made.steps.filter(node="n3").exists()


def end_of_waiting(made):
    FlowRun.objects.filter(id=made.id).update(tokens=[{**made.tokens[0], "due": timezone.now().isoformat()}])
    run.wake(made.id)


def test_runs_of_an_earlier_owner_say_nothing_about_the_flow(office, sara):
    """Sara leaves while two of her runs wait."""
    give(office.lina, MANAGE, {"project": office.web.id})
    needs_owner = Notification.objects.filter(data__pz__kind="auto.rule_needs_owner")
    rule = waiting_flow(office, sara, values("n3", "a"))
    old = [start(rule), start(rule)]
    flows.publish(office.lina, rule.id, seen(rule))
    take(sara.grant)
    for made in old:
        end_of_waiting(made)
    settle()
    assert {FlowRun.objects.get(id=made.id).error for made in old} == {"author_lost_access"}
    rule.refresh_from_db()
    assert (rule.state, rule.author, rule.consecutive_failures) == ("on", office.lina, 0) and not needs_owner.exists()


def test_a_lost_owner_is_told_once(office, sara):
    give(office.lina, MANAGE, {"project": office.web.id})
    rule = waiting_flow(office, sara, values("n3", "a"))
    for made in (start(rule), start(rule)):
        end_of_waiting(made)
    take(sara.grant)
    settle()
    rule.refresh_from_db()
    assert (rule.state, rule.stopped_because) == ("paused", "author_gone")
    assert Notification.objects.filter(receiver=office.lina, data__pz__kind="auto.rule_needs_owner").count() == 1


def test_failures_in_a_row_pause_it(office, sara):
    rule = flow(sara, office.web, START, node("n2", "task_comment", item="WEB-999", text="Hi"))
    for _ in range(health.LIMIT):
        rule.refresh_from_db()
        assert rule.state == "on"
        start(rule)
    rule.refresh_from_db()
    assert (rule.state, rule.stopped_because) == ("off", "failures")


# Testing.


def test_a_test_without_effects(office, sara, outside):
    task = make_task(office.web, "Ship it")
    nodes = (
        node("n1", "task_created"),
        node("n2", "task_comment", text="Hi"),
        node("n3", "task_create", project=str(office.web.id), title="{{ trigger.task.title }}!"),
        node("n4", "test_call", text="{{ steps.n3.task.title }}"),
        node("n5", "wait"),
        node("n6", "ask_approval", people=[{"person": str(office.lina.id)}], title="OK?"),
        node("n7", "notify", to=[{"person": str(office.lina.id)}], text="Hi"),
        node("n8", "send_email", to=["omar@example.org"], subject="Hi", text="Hi"),
    )
    lines = "n1 n2, n2 n3, n3 n4, n4 n5, n5 n6, n6:approved n7, n7 n8"
    before = Job.objects.count(), Issue.objects.count()
    made = try_out(sara, draft(sara, office.web, *nodes, lines=lines), item=str(task.id))
    assert (made.status, made.preview, made.source) == ("done", True, "test")
    assert output(made, "n2")["_preview"] and output(made, "n2")["task"]["title"] == "Ship it"
    assert output(made, "n4") == {"_preview": True, "text": "Ship it!"}
    assert [row[0] for row in done(made)] == [f"n{i}" for i in range(2, 9)] and not outside.calls
    assert not IssueComment.objects.exists() and Issue.objects.count() == before[1]
    assert not Job.objects.exclude(kind__in=(run.JOB, "items.changed")).filter(state="queued").exists()


def test_a_test_has_the_limits_of_a_published_flow(office, sara):
    many = [{"name": f"v{i}", "value": "{{ trigger.by.name }}" * 5} for i in range(41)]
    made = try_out(sara, draft(sara, office.web, START, node("n2", "set_values", rows=many)))
    assert (made.status, made.error) == ("failed", "too_many_expressions")
    # Each of them is allowed alone.
    long = values("n2", "x" * 4000), values("n3", "{{ steps.n2.v }}" * 15)
    large = node("n4", "set_values", rows=[{"name": f"v{i}", "value": "{{ steps.n3.v }}"} for i in range(5)])
    made = try_out(sara, draft(sara, office.web, START, *long, large))
    assert (made.status, made.error, len(output(made, "n3")["v"])) == ("failed", "value_too_large", 60000)


def test_a_test_with_effects_up_to_one_step(office, sara):
    task = make_task(office.web)
    nodes = (
        node("n1", "task_created"),
        node("n2", "task_comment", text="Hi"),
        node("n3", "task_comment", text="Never"),
        node("n4", "task_comment", text="Elsewhere"),
    )
    rule = draft(sara, office.web, *nodes, lines="n1 n2, n2 n3, n1 n4")
    made = try_out(sara, rule, item="WEB-1", until="n2", preview=False)
    assert made.status == "done" and [row[0] for row in done(made)] == ["n2"]
    assert [each.issue_id for each in IssueComment.objects.all()] == [task.id]
    # The same draft is one version, and no test counts as a failure or a version of its own.
    try_out(sara, rule, item="WEB-1")
    assert Version.objects.count() == 1 and flows.versions(rule) == []


def test_old_runs_are_removed(office, sara):
    rule = flow(sara, office.web, START, values("n2", "a"))
    old, new = start(rule), start(rule)
    trial = try_out(sara, draft(sara, office.web, START, values("n2", "a")))
    long_ago = timezone.now() - timedelta(days=91)
    FlowRun.objects.filter(id__in=(old.id, trial.id)).update(started_at=long_ago)
    Version.objects.update(created_at=long_ago)
    prune_runs({})
    assert [row.id for row in FlowRun.objects.all()] == [new.id]
    # What was published can be restored for as long as the flow is there.
    assert [version.number for version in Version.objects.all()] == [1]
