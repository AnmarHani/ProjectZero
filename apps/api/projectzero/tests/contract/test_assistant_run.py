# SPDX-License-Identifier: AGPL-3.0-only

"""A confirmed plan runs once, as the person, through the same gate and the same views as a press on the screen."""

import json
import pathlib
import uuid
from datetime import date, timedelta

import pytest
from asgiref.sync import async_to_sync
from django.test import AsyncClient, Client
from django.utils import timezone
from freezegun import freeze_time

from projectzero.ai.assistant import actions, meta, seal
from projectzero.ai.assistant import run as running
from projectzero.ai.run_models import Run, RunStep
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.items.personal_models import PersonalTask
from projectzero.tests.ai import put
from projectzero.tests.give import give, take
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Cycle, CycleIssue, Issue, Label, Module, ModuleIssue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]

URL = "/api/pz/assistant/run/"
LATEST = "/api/pz/assistant/runs/latest/"


@pytest.fixture(autouse=True)
def ai_on(office):  # noqa: F811
    put(LLM_ENABLED="1", LLM_BASE_URL="http://10.0.0.5:8080", LLM_MODEL="small")


@pytest.fixture
def plan():
    return uuid.uuid4()


def new_item(project, title="Book the van", after=(), **fields):
    return actions.make("item.create", {"project_id": str(project.id), "title": title, **fields}, after=list(after))


def new_task(title="Renew the domain", **fields):
    return actions.make("personal.create", {"title": title, **fields})


def signed(user, plan, *actions_, first=1):
    """The steps of a body, each checked as it was proposed."""
    return [
        {"signed": seal.sign(user, plan, n, action), "fields": {}, "anyway": False}
        for n, action in enumerate(actions_, first)
    ]


def confirm(user, steps, **headers):
    browser = Client(headers=headers)
    browser.force_login(user)
    return browser.post(URL, json.dumps({"steps": steps}), content_type="application/json")


def results(response):
    assert response.status_code == 200, response.content
    return response.json()["results"]


def states(response):
    return [(result["n"], result["state"], result["code"]) for result in results(response)]


# Once


def test_a_plan_runs_once(office, plan):  # noqa: F811
    web = office.web
    steps = signed(
        office.sara,
        plan,
        new_item(web, description="Thursday morning\nThe big one", state_id=str(web.states["started"].id)),
        new_item(web, "Send the price list", assignee_ids=[str(office.lina.id)], priority="high"),
        new_task(due_on="2026-12-20"),
    )
    first = confirm(office.sara, steps)
    assert states(first) == [(1, "done", None), (2, "done", None), (3, "done", None)]
    van, prices = Issue.objects.filter(project=web).order_by("sequence_id")
    assert results(first)[0] == {
        "n": 1,
        "state": "done",
        "code": None,
        "message": "Done.",
        "fields": [],
        "thing": {"kind": "item", "id": str(van.id), "ref": "WEB-1", "link": "/northwind/browse/WEB-1/"},
        "now": {},
    }
    assert first.json()["id"] == str(plan)
    assert (van.name, van.state_id, van.description_html) == (
        "Book the van",
        web.states["started"].id,
        "<p>Thursday morning</p><p>The big one</p>",
    )
    assert (prices.priority, list(prices.assignees.all())) == ("high", [office.lina])
    [task] = PersonalTask.objects.of(office.sara.id).filter(title="Renew the domain")
    assert task.due_on == date(2026, 12, 20)
    assert results(first)[2]["thing"] == {
        "kind": "personal",
        "id": str(task.id),
        "ref": None,
        "link": f"/northwind/profile/{office.sara.id}/personal-tasks",
    }

    again = confirm(office.sara, steps)
    assert states(again) == states(first)
    assert [result["thing"] for result in results(again)[:2]] == [result["thing"] for result in results(first)[:2]]
    assert results(again)[2]["thing"]["id"] is None, "nothing about a personal task is kept"
    assert Issue.objects.filter(project=web).count() == 2
    assert PersonalTask.objects.of(office.sara.id).filter(title="Renew the domain").count() == 1


def test_through_the_asynchronous_server(office, plan):  # noqa: F811
    """As the API runs in production, where the request has no WSGI environment to copy."""
    browser = AsyncClient()
    browser.force_login(office.sara)
    body = json.dumps({"steps": signed(office.sara, plan, new_item(office.web))})
    response = async_to_sync(browser.post)(URL, body, content_type="application/json")
    assert states(response) == [(1, "done", None)]
    assert Issue.objects.get().name == "Book the van"


def test_the_rows_hold_no_text(office, plan):  # noqa: F811
    confirm(office.sara, signed(office.sara, plan, new_item(office.web), new_task()))
    item = Issue.objects.get(project=office.web)
    rows = RunStep.objects.filter(run_id=plan).order_by("n").values("n", "kind", "thing_id", "project_id")
    assert list(rows) == [
        {"n": 1, "kind": "item", "thing_id": item.id, "project_id": office.web.id},
        {"n": 2, "kind": "", "thing_id": None, "project_id": None},
    ]
    assert Run.objects.get(id=plan).user == office.sara


def test_only_the_steps_sent_run(office, plan):  # noqa: F811
    first, second = signed(office.sara, plan, new_item(office.web, "One"), new_item(office.web, "Two"))
    assert states(confirm(office.sara, [second])) == [(2, "done", None)]
    assert list(Issue.objects.values_list("name", flat=True)) == ["Two"]
    assert states(confirm(office.sara, [first, second])) == [(1, "done", None), (2, "done", None)]
    assert Issue.objects.count() == 2


# What is recorded


@pytest.mark.feature("assistant")
def test_work_items_are_recorded_with_the_mark_and_personal_tasks_are_not(office, plan):  # noqa: F811
    labelled = Label.objects.create(name="Print", project=office.web, workspace=office.workspace)
    confirm(office.sara, signed(office.sara, plan, new_item(office.web, label_ids=[str(labelled.id)]), new_task()))
    [entry] = AuditEntry.objects.all()
    item = Issue.objects.get()
    assert (entry.action, entry.actor_id, entry.ai_assisted) == ("item.changed_with_ai", office.sara.id, True)
    assert (entry.target_id, entry.target_ref, entry.project_id) == (str(item.id), "WEB-1", office.web.id)
    assert entry.after == {"keys": ["label_ids", "title"]}, "the names of the fields, and no value"


def test_the_browser_cannot_claim_the_mark(office, plan):  # noqa: F811
    refused = confirm(office.sara, signed(office.sara, plan, new_item(office.web)), **{"X-PZ-AI-Assisted": "1"})
    assert (refused.status_code, refused.json()["code"]) == (400, "ai_header_not_allowed")
    assert not Issue.objects.exists()


def test_plane_sends_its_tasks_after_the_step_is_saved(office, plan, django_capture_on_commit_callbacks):  # noqa: F811
    with django_capture_on_commit_callbacks() as sent:
        confirm(office.sara, signed(office.sara, plan, new_item(office.web)))
    assert sent, "Plane's history of the new item"
    ended = Cycle.objects.create(
        name="Last week",
        project=office.web,
        workspace=office.workspace,
        start_date=timezone.now() - timedelta(days=14),
        end_date=timezone.now() - timedelta(days=7),
        owned_by=office.sara,
    )
    with django_capture_on_commit_callbacks() as sent:
        refused = confirm(office.sara, signed(office.sara, uuid.uuid4(), new_item(office.web, cycle_id=str(ended.id))))
    assert states(refused) == [(1, "failed", "invalid")]
    assert not sent, "the item was taken back with the step, and with it everything Plane meant to send"


# Refusals of the whole call


def test_actions_that_are_not_the_callers_look_like_nothing(office, plan):  # noqa: F811
    nothing = confirm(office.sara, [{"signed": "x", "fields": {}, "anyway": False}])
    assert (nothing.status_code, nothing.json()["code"]) == (404, "not_found")
    for steps in (
        signed(office.lina, plan, new_item(office.web)),
        signed(office.sara, plan, new_item(office.web))
        + signed(office.sara, uuid.uuid4(), new_item(office.web), first=2),
        signed(office.sara, plan, new_item(office.web)) * 2,
    ):
        refused = confirm(office.sara, steps)
        assert (refused.status_code, refused.content) == (404, nothing.content)
    assert not Issue.objects.exists() and not Run.objects.exists()


def test_a_plan_older_than_half_an_hour(office, plan):  # noqa: F811
    with freeze_time(timezone.now() - timedelta(minutes=31)):
        steps = signed(office.sara, plan, new_item(office.web))
    refused = confirm(office.sara, steps)
    assert (refused.status_code, refused.json()["code"]) == (409, "plan_expired")
    assert refused.json()["message"] == "This plan is more than 30 minutes old. Ask again."
    assert not Issue.objects.exists()


def test_ai_switched_off_before_confirm(office, plan):  # noqa: F811
    put(LLM_ENABLED="0")
    refused = confirm(office.sara, signed(office.sara, plan, new_item(office.web)))
    assert (refused.status_code, refused.json()["code"]) == (409, "ai_off")
    assert refused.json()["message"] == "AI help was switched off. Nothing was changed."
    assert not Issue.objects.exists()


def test_too_many_steps_and_none(office, plan):  # noqa: F811
    steps = signed(office.sara, plan, *[new_item(office.web)] * (meta.MAX_STEPS + 1))
    refused = confirm(office.sara, steps)
    assert (refused.status_code, refused.json()["code"]) == (422, "too_many_steps")
    assert refused.json()["details"] == {"limit": 50}
    assert confirm(office.sara, []).status_code == 422
    unknown = confirm(office.sara, [{**steps[0], "title": "Something else"}])
    assert (unknown.status_code, unknown.json()["details"]) == (400, {"fields": {"title": "unknown"}})
    assert not Issue.objects.exists()


# Refusals of one step


def test_a_refused_step_does_not_stop_the_others(office, plan):  # noqa: F811
    steps = signed(
        office.sara, plan, new_item(office.finance), new_item(office.web), new_item(office.web, priority="x")
    )
    assert states(confirm(office.sara, steps)) == [
        (1, "failed", "not_found"),
        (2, "done", None),
        (3, "failed", "invalid"),
    ]
    assert results(confirm(office.sara, steps))[0]["message"] == "Not done. It was not found, or you cannot open it."
    assert list(RunStep.objects.values_list("n", flat=True)) == [2]


def test_a_viewer_adds_nothing(office, plan):  # noqa: F811
    refused = results(confirm(office.vera, signed(office.vera, plan, new_item(office.web))))
    assert refused[0] | {"message": None} == {
        "n": 1,
        "state": "failed",
        "code": "no_right",
        "message": None,
        "fields": ["project_id"],
        "thing": None,
        "now": {},
    }
    assert not Issue.objects.exists()


def test_a_refused_step_can_be_corrected_and_confirmed_again(office, plan):  # noqa: F811
    [step] = signed(office.sara, plan, new_item(office.finance))
    assert states(confirm(office.sara, [step])) == [(1, "failed", "not_found")]
    corrected = {**step, "fields": {"project_id": str(office.web.id)}}
    assert states(confirm(office.sara, [corrected])) == [(1, "done", None)]
    assert Issue.objects.get().project == office.web


@pytest.mark.parametrize(
    "fields, wrong",
    [
        ({"title": "  "}, ["title"]),
        ({"title": "x" * 256}, ["title"]),
        ({"title": None}, ["title"]),
        ({"priority": "soon"}, ["priority"]),
        ({"priority": {}}, ["priority"]),
        ({"label_ids": [[]]}, ["label_ids"]),
        ({"assignee_ids": [{}]}, ["assignee_ids"]),
        ({"unknown": None}, ["unknown"]),
        ({"project_id": False}, ["project_id"]),
        ({"project_id": []}, ["project_id"]),
        ({"project_id": ""}, ["project_id"]),
        ({"target_date": "next week"}, ["target_date"]),
        ({"start_date": "2026-12-20", "target_date": "2026-12-19"}, ["start_date", "target_date"]),
        ({"assignee_ids": "lina"}, ["assignee_ids"]),
        ({"label_ids": [1]}, ["label_ids"]),
        ({"stickies": [1]}, ["stickies"]),
        ({"done": True}, ["done"]),
    ],
)
def test_corrected_fields_are_checked_again(office, plan, fields, wrong):  # noqa: F811
    [step] = signed(office.sara, plan, new_item(office.web))
    [result] = results(confirm(office.sara, [{**step, "fields": fields}]))
    assert (result["state"], result["code"], result["fields"]) == ("failed", "invalid", wrong)
    assert result["message"] == "Not done. A value needs a correction."
    assert not Issue.objects.exists()


def test_what_a_value_names_must_be_in_the_project_and_open_to_the_person(office, plan):  # noqa: F811
    web, finance = office.web, office.finance
    elsewhere = {
        "state_id": str(finance.states["started"].id),
        "label_ids": [str(Label.objects.create(name="X", project=finance, workspace=office.workspace).id)],
        "assignee_ids": [str(office.vera.id)],
        "cycle_id": str(
            Cycle.objects.create(name="C", project=finance, workspace=office.workspace, owned_by=office.vera).id
        ),
        "module_ids": [str(Module.objects.create(name="M", project=finance, workspace=office.workspace).id)],
    }
    [step] = signed(office.sara, plan, new_item(web))
    [result] = results(confirm(office.sara, [{**step, "fields": elsewhere}]))
    assert (result["code"], result["fields"]) == ("invalid", sorted(elsewhere))
    assert not Issue.objects.exists()


def test_a_cycle_and_modules_of_the_project(office, plan):  # noqa: F811
    web = office.web
    cycle = Cycle.objects.create(name="This week", project=web, workspace=office.workspace, owned_by=office.sara)
    modules = [Module.objects.create(name=name, project=web, workspace=office.workspace) for name in ("A", "B")]
    fields = {"cycle_id": str(cycle.id), "module_ids": [str(module.id) for module in modules]}
    assert states(confirm(office.sara, signed(office.sara, plan, new_item(web, **fields)))) == [(1, "done", None)]
    item = Issue.objects.get()
    assert CycleIssue.objects.get(issue=item).cycle == cycle
    assert set(ModuleIssue.objects.filter(issue=item).values_list("module", flat=True)) == {m.id for m in modules}


# Create in


def test_a_new_work_item_becomes_a_personal_task(office, plan):  # noqa: F811
    action = new_item(
        office.web, description="Notes", target_date="2026-12-21", state_id=str(office.web.states["completed"].id)
    )
    [step] = signed(office.sara, plan, action)
    [result] = results(confirm(office.sara, [{**step, "fields": {"project_id": None}}]))
    assert (result["state"], result["thing"]["kind"]) == ("done", "personal")
    task = PersonalTask.objects.of(office.sara.id).get(title="Book the van")
    assert (task.notes, task.due_on, bool(task.done_at)) == ("Notes", date(2026, 12, 21), True)
    assert not Issue.objects.exists() and not AuditEntry.objects.exists()


def test_a_personal_task_becomes_a_work_item(office, plan):  # noqa: F811
    [step] = signed(office.sara, plan, new_task(notes="Before Friday", due_on="2026-12-21", done=True))
    [result] = results(confirm(office.sara, [{**step, "fields": {"project_id": str(office.web.id)}}]))
    assert (result["state"], result["thing"]["ref"]) == ("done", "WEB-1")
    item = Issue.objects.get()
    assert (item.name, item.target_date, item.state) == (
        "Renew the domain",
        date(2026, 12, 21),
        office.web.states["completed"],
    )
    assert item.description_html == "<p>Before Friday</p>"
    assert not PersonalTask.objects.of(office.sara.id).filter(title="Renew the domain").exists()


def test_bad_corrections_do_not_reach_the_database_during_conversion(office, plan):  # noqa: F811
    steps = signed(office.sara, plan, new_task(done=True), new_item(office.web))
    steps[0]["fields"] = {"project_id": "bad"}
    steps[1]["fields"] = {"project_id": None, "state_id": "bad"}
    failures = results(confirm(office.sara, steps))
    assert [(row["code"], row["fields"]) for row in failures] == [
        ("invalid", ["project_id"]),
        ("invalid", ["state_id"]),
    ]
    assert not RunStep.objects.exists()


# Steps that wait for another


def test_a_step_waits_for_the_one_it_needs(office, plan):  # noqa: F811
    first, second, third = signed(
        office.sara,
        plan,
        new_item(office.finance, "Parent"),
        new_item(office.web, "Waits for 1", after=[1]),
        new_item(office.web, "Waits for 4", after=[4]),
    )
    response = confirm(office.sara, [first, second, third])
    assert states(response) == [(1, "failed", "not_found"), (2, "needs_step", None), (3, "needs_step", None)]
    assert results(response)[1]["message"] == "Not done. The work item above it was not created."
    corrected = {**first, "fields": {"project_id": str(office.web.id)}}
    assert states(confirm(office.sara, [corrected])) == [(1, "done", None)]
    assert states(confirm(office.sara, [second])) == [(2, "done", None)], "step 1 ran in an earlier Confirm"


def test_an_audit_failure_rolls_back_the_parent_and_stops_its_dependents(office, plan, monkeypatch, caplog):  # noqa: F811
    record = running.audit.record

    def fail(*args, **kwargs):
        if args and args[0] == running.CHANGED_WITH_AI:
            raise RuntimeError("Private marker from a failed write")
        return record(*args, **kwargs)

    steps = signed(office.sara, plan, new_item(office.web), new_item(office.web, after=[1]), new_task())
    with monkeypatch.context() as patch:
        patch.setattr(running.audit, "record", fail)
        assert states(confirm(office.sara, steps)) == [
            (1, "failed", "not_done"),
            (2, "needs_step", None),
            (3, "done", None),
        ]
    assert not Issue.objects.exists() and not AuditEntry.objects.exists()
    assert "Private marker" not in caplog.text
    assert list(RunStep.objects.values_list("n", flat=True)) == [3]
    assert states(confirm(office.sara, steps)) == [(1, "done", None), (2, "done", None), (3, "done", None)]
    assert AuditEntry.objects.filter(action=running.CHANGED_WITH_AI).count() == 2


def test_a_retried_child_receives_the_previously_committed_parent(office, plan, monkeypatch):  # noqa: F811
    parent, child = signed(office.sara, plan, new_item(office.web), new_item(office.web, "Child", after=[1]))
    done = results(confirm(office.sara, [parent]))[0]["thing"]
    runner = running.RUNNERS["item.create"]
    seen = {}

    def create(request, fields, earlier):
        seen.update(earlier)
        return runner.run(request, fields, earlier)

    monkeypatch.setitem(running.RUNNERS, "item.create", runner._replace(run=create))
    assert states(confirm(office.sara, [child])) == [(2, "done", None)]
    assert seen[1] == running.Thing("item", uuid.UUID(done["id"]), office.web.id)


# A change that meets a value that changed


@pytest.fixture
def change(monkeypatch):
    """A kind of action that changes a personal task's priority, and what the task's priority is now."""
    now = {"priority": "low"}
    monkeypatch.setitem(actions.KINDS, "test.change", {"title": True, "priority": False})

    def changed(user, action, fields):
        return {name: value for name, value in now.items() if action["before"].get(name) != value}

    def run(request, fields, done):
        return running.Thing("personal", running.call(request, "POST", "/api/pz/me/personal-tasks/", fields)["id"])

    monkeypatch.setitem(running.RUNNERS, "test.change", running.Runner(run, changed))
    return now


@pytest.mark.feature("assistant")
def test_a_value_that_changed_since_the_plan_was_made(office, plan, change):  # noqa: F811
    action = actions.make("test.change", {"title": "Renew", "priority": "high"}, before={"priority": "medium"})
    [step] = signed(office.sara, plan, action)
    [result] = results(confirm(office.sara, [step]))
    assert (result["state"], result["fields"], result["now"]) == ("changed", ["priority"], {"priority": "low"})
    assert result["message"] == "Not changed. It was changed after the plan was made."
    assert not PersonalTask.objects.of(office.sara.id).filter(title="Renew").exists()
    assert states(confirm(office.sara, [{**step, "anyway": True}])) == [(1, "done", None)]
    assert PersonalTask.objects.of(office.sara.id).get(title="Renew").priority == "high"


def test_an_address_that_does_not_exist_answers_like_a_closed_one(office, plan, change, monkeypatch):  # noqa: F811
    def run(request, fields, done):
        running.call(request, "POST", "/api/pz/nothing-here/", fields)

    monkeypatch.setitem(running.RUNNERS, "test.change", running.Runner(run))
    [step] = signed(office.sara, plan, actions.make("test.change", {"title": "x"}))
    assert states(confirm(office.sara, [step])) == [(1, "failed", "not_found")]


# Afterwards


@pytest.mark.feature("assistant")
def test_the_latest_run_of_the_day(office, plan):  # noqa: F811
    browser = Client()
    browser.force_login(office.sara)
    assert browser.get(LATEST).json() == {"id": None}
    confirm(office.sara, signed(office.sara, plan, new_item(office.finance), new_item(office.web), new_task()))
    latest = browser.get(LATEST).json()
    assert (latest["id"], [result["n"] for result in latest["results"]]) == (str(plan), [2, 3])
    assert latest["results"][0]["thing"]["ref"] == "WEB-1"
    assert latest["results"][1]["thing"] is None
    other = Client()
    other.force_login(office.lina)
    assert other.get(LATEST).json() == {"id": None}
    Run.objects.update(created_at=timezone.now() - timedelta(hours=25))
    assert browser.get(LATEST).json() == {"id": None}


def test_access_lost_after_review_and_after_confirm(office, plan):  # noqa: F811
    held = give(office.sara, "editor", {"project": office.finance.id})
    steps = signed(office.sara, plan, new_item(office.finance), new_item(office.web))
    take(held)
    assert states(confirm(office.sara, steps)) == [(1, "failed", "not_found"), (2, "done", None)]
    held = give(office.sara, "editor", {"project": office.finance.id})
    [created] = results(confirm(office.sara, steps[:1]))
    assert created["thing"]["ref"] == "FIN-1"
    take(held)
    assert results(confirm(office.sara, steps))[0]["thing"] is None
    browser = Client()
    browser.force_login(office.sara)
    latest = browser.get(LATEST).json()["results"]
    assert latest[0]["thing"] is None and latest[1]["thing"]["ref"] == "WEB-1"
    assert Issue.objects.count() == 2


def test_a_failed_cleanup_schedule_never_leaves_an_untracked_run(office, plan, monkeypatch):  # noqa: F811
    def unavailable(*args, **kwargs):
        raise RuntimeError("Job queue unavailable")

    steps = signed(office.sara, plan, new_item(office.web))
    with monkeypatch.context() as patch:
        patch.setattr(running.jobs, "enqueue", unavailable)
        with pytest.raises(RuntimeError, match="Job queue unavailable"):
            confirm(office.sara, steps)
    assert not Run.objects.exists() and not Issue.objects.exists()
    assert states(confirm(office.sara, steps)) == [(1, "done", None)]
    assert Job.objects.filter(kind=running.FORGET).count() == 1


def test_runs_are_forgotten_after_a_day(office, plan):  # noqa: F811
    confirm(office.sara, signed(office.sara, plan, new_item(office.web)))
    [job] = Job.objects.filter(kind=running.FORGET)
    held = Run.objects.get()
    assert job.run_at == held.created_at + timedelta(hours=24)
    newer = Run.objects.create(id=uuid.uuid4(), user=office.lina)
    Run.objects.filter(id=plan).update(created_at=timezone.now() - timedelta(hours=25))
    Job.objects.all().delete()
    running.forget({})
    assert list(Run.objects.all()) == [newer]
    assert not RunStep.objects.exists()
    assert Job.objects.get(kind=running.FORGET).run_at == newer.created_at + timedelta(hours=24)
    assert Issue.objects.count() == 1, "what was done stays"


def test_at_the_expiry_instant_a_run_is_not_requeued_for_the_same_time(office, plan):  # noqa: F811
    confirm(office.sara, signed(office.sara, plan, new_task()))
    job = Job.objects.get(kind=running.FORGET)
    at = job.run_at
    job.delete()
    with freeze_time(at):
        assert running.latest(office.sara) == {"id": None}
        running.forget({})
    assert not Run.objects.exists() and not Job.objects.filter(kind=running.FORGET).exists()


def test_only_the_run_and_the_tools_call_addresses_as_the_person():
    """`gate.inner` lets the server do what the person could do. Each new caller must be read with that in mind."""
    root = pathlib.Path(running.__file__).parents[3]
    importers = {
        str(path.relative_to(root))
        for path in (root / "projectzero").rglob("*.py")
        if "tests" not in path.parts
        and ("gate.inner" in (text := path.read_text()) or "gate import inner" in text)
        and path.name != "inner.py"
    }
    assert importers == {"projectzero/ai/assistant/run.py", "projectzero/mcp/calls.py"}
