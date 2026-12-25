# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811

"""Edits of work already on the page are proposals about those rows only."""

import json
from datetime import date

import pytest

from projectzero.ai.assistant import refs, seal
from projectzero.tests.ai import call, put
from projectzero.tests.contract.test_assistant_run import confirm, results, states
from projectzero.tests.office import URL, of, office, task, told  # noqa: F401
from plane.db.models import Issue, IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]


@pytest.fixture
def propose(fake_ai, office):
    def ask(text, *, user=None, model="change", says=None, status=200, **extra):
        if isinstance(says, list):
            says = {"steps": says}
        fake_ai.says = json.dumps(says) if says is not None else None
        report = {"address": fake_ai.url, "model": model, "schema_ok": True}
        put(
            LLM_ENABLED="1",
            LLM_PER_PERSON_HOURLY="100",
            LLM_BASE_URL=fake_ai.url,
            LLM_MODEL=model,
            LLM_LAST_TEST=json.dumps(report),
        )
        response, events = call(user or office.sara, URL, {"text": text, **extra})
        assert response.status_code == status, response.status_code
        return events

    return ask


def item(project, title="Book the van", **values):
    return Issue.objects.create(project=project, state=project.states["unstarted"], name=title, **values)


def confirmed(events, **values):
    return [{"signed": row["signed"], "fields": {}, "anyway": False, **values} for row in of("step", events)]


def test_references(office):
    one, two, three, four = [item(office.web, title) for title in ("Boxes", "Shop", "Rabbit", "Van")]
    where = {"project": office.web.id, "item": one.id, "items": [two.id, three.id]}
    lines = [{"n": n, "kind": "item", "id": row.id} for n, row in enumerate((one, two, three, four), 1)]
    for text, expected in [
        ("WEB-1 و WEB-3", [one, three]),
        ("this", [one]),
        ("هذا", [one]),
        ("these", [two, three]),
        ("هؤلاء", [two, three]),
        ("the first two", [one, two]),
        ("آخر اثنتين", [three, four]),
        ("2 and 4", [two, four]),
        ("٢ و٤", [two, four]),
        ('"Rab"', [three]),
        ("«Box»", [one]),
    ]:
        assert [t.id for t in refs.find(office.sara, text, where, lines)] == [row.id for row in expected], text


def test_proposed_edits_only_read_minimal_lines_and_confirm_once(propose, office, fake_ai):
    a, b = [item(office.web, title, description_html="SECRET") for title in ("Book the van", "Boxes")]
    events = propose("Put WEB-1 and WEB-2 in progress and give them to Sara")
    assert not of("error", events)
    first, second = of("step", events)
    _, sent = told(fake_ai)
    assert "SECRET" not in sent and "Lina" not in sent
    for row, step in [(a, first), (b, second)]:
        assert str(row.id) not in sent and row.name in sent
        assert step["kind"] == "item.change"
        assert step["before"] == {"state_id": str(row.state_id), "assignee_ids": []}
        assert step["fields"] == {
            "item_id": str(row.id),
            "state_id": str(office.web.states["started"].id),
            "assignee_ids": [str(office.sara.id)],
        }
    assert list(Issue.objects.filter(state=a.state)) and not a.issue_assignee.exists()
    Issue.objects.filter(id=b.id).update(priority="low")
    for _ in range(2):
        assert states(confirm(office.sara, confirmed(events))) == [(1, "done", None), (2, "done", None)]
    b.refresh_from_db()
    assert b.priority == "low" and b.state_id == office.web.states["started"].id
    assert b.issue_assignee.filter(assignee=office.sara).count() == 1


def test_bulk_sends_only_count(propose, office, fake_ai):
    ids = [str(item(office.web, f"PRIVATE {i}").id) for i in range(40)]
    events = propose("move these to Monday", model="change_all", where={"items": ids})
    assert len(of("step", events)) == 40
    _, sent = told(fake_ai)
    assert "40" in sent and "PRIVATE" not in sent and ids[0] not in sent


def test_never_discloses_hidden_refs_or_moves_between_projects(propose, office, fake_ai):
    item(office.finance)
    item(office.web)
    for name in ("FIN-1", "WEB-404"):
        events = propose(f"Split {name} into sub-items")
        assert of("error", events)[0]["code"] == "nothing_found"
    events = propose("Move WEB-1 to Marketing")
    assert of("error", events)[0]["code"] == "cannot_do_this" and not of("step", events)
    assert not fake_ai.requests


def test_compare_only_fields_being_written(propose, office):
    row = item(office.web)
    events = propose("Set WEB-1 to Done", says=[{"do": "change", "on": [1], "status": "completed"}])
    started = office.web.states["started"]
    Issue.objects.filter(id=row.id).update(state=started)
    [result] = results(confirm(office.sara, confirmed(events)))
    assert result["state"] == "changed" and result["now"] == {"state_id": str(started.id)}
    row.refresh_from_db()
    assert row.state == started
    assert states(confirm(office.sara, confirmed(events, anyway=True))) == [(1, "done", None)]
    row.refresh_from_db()
    assert row.state == office.web.states["completed"]


def test_read_only_and_retargeting(propose, office):
    row, other = item(office.web), item(office.web)
    args = {"says": [{"do": "change", "on": [1], "priority": "high"}]}
    events = propose("Set WEB-1 to high", user=office.vera, **args)
    [step] = of("step", events)
    assert not step["can_run"] and step["why_not"] == "no_right"
    assert states(confirm(office.vera, confirmed(events, anyway=True))) == [(1, "failed", "no_right")]
    events = propose("Set WEB-1 to high", **args)
    assert states(confirm(office.sara, confirmed(events, fields={"item_id": str(other.id)}))) == [
        (1, "failed", "invalid")
    ]
    assert not Issue.objects.filter(id__in=[row.id, other.id], priority="high").exists()


def test_comment_and_split(propose, office, fake_ai):
    row = item(office.web, description_html="<p>Read this for splitting</p>")
    where = {"item": str(row.id)}
    events = propose("Split this into sub-items", where=where, says=[{"do": "create", "under": 1, "title": "Book"}])
    assert "Read this for splitting" in told(fake_ai)[1]
    assert of("step", events)[0]["fields"]["parent"] == str(row.id)
    assert states(confirm(office.sara, confirmed(events))) == [(1, "done", None)]
    assert Issue.objects.filter(parent=row, name="Book").exists()
    events = propose("Comment on WEB-1", says=[{"do": "comment", "on": [1], "text": "Book <b>today</b>"}])
    assert of("step", events)[0]["fields"]["text"] == "Book today"
    amended = confirmed(events, fields={"text": "<script>Hello</script>"})
    assert states(confirm(office.sara, amended)) == [(1, "done", None)]
    assert "&lt;script&gt;" in IssueComment.objects.get(issue=row).comment_html


def test_personal_change_and_move(propose, office):
    first = task(office.sara, "Boxes")
    events = propose("Complete my personal tasks", says=[{"do": "change", "on": "all", "status": "done"}])
    assert states(confirm(office.sara, confirmed(events))) == [(1, "done", None)]
    first.refresh_from_db()
    assert first.done_at
    other = task(office.sara, "Van")
    events = propose("Move my personal tasks to Website relaunch", where={"project": str(office.web.id)})
    [step] = of("step", events)
    assert step["kind"] == "personal.move" and step["fields"]["task_id"] == str(other.id)
    assert states(confirm(office.sara, confirmed(events))) == [(1, "done", None)]
    assert Issue.objects.filter(project=office.web, name="Van").count() == 1


@pytest.mark.parametrize(
    "field,new",
    [
        ("notes", "PRIVATE new notes"),
        ("checklist", [{"text": "PRIVATE new entry", "done": False}]),
        ("checklist", [{"text": "PRIVATE original entry", "done": True}]),
        ("title", "PRIVATE new title"),
        ("priority", "urgent"),
        ("due_on", date(2028, 1, 2)),
    ],
)
def test_personal_move_requires_fresh_review_after_edit(propose, office, field, new):
    row = task(
        office.sara,
        "Booked",
        notes="PRIVATE original notes",
        checklist=[{"text": "PRIVATE original entry", "done": False}],
    )
    events = propose("Move my personal tasks to Website relaunch", where={"project": str(office.web.id)})
    [step] = of("step", events)
    assert step["kind"] == "personal.move"
    _, _, signed = seal.read(office.sara, step["signed"])
    assert "PRIVATE" not in json.dumps([events, signed])

    setattr(row, field, new)
    row.save(update_fields=[field])
    for anyway in (False, True):
        response = confirm(office.sara, confirmed(events, anyway=anyway))
        assert states(response) == [(1, "failed", "move_changed")]
        assert b"PRIVATE" not in response.content
        assert not Issue.objects.filter(project=office.web).exists()
        row.refresh_from_db()
        assert getattr(row, field) == new


def test_unversioned_move_requires_a_new_proposal(propose, office):
    from django.utils import timezone

    row = task(office.sara, "Van", notes="Private until reviewed")
    events = propose("Move my personal tasks to Website relaunch")
    [step] = confirmed(events)
    plan, n, action = seal.read(office.sara, step["signed"])
    action.pop("revision")
    legacy = {"signed": seal.sign(office.sara, plan, n, action), "anyway": True}
    assert states(confirm(office.sara, [legacy])) == [(1, "failed", "move_changed")]
    assert not Issue.objects.filter(project=office.web).exists()

    reviewed = propose("Move my personal tasks to Website relaunch")
    # A reminder is never copied into the work item.
    row.reminded_at = timezone.now()
    row.save(update_fields=["reminded_at"])
    assert states(confirm(office.sara, confirmed(reviewed))) == [(1, "done", None)]
    assert "Private until reviewed" in Issue.objects.get(project=office.web).description_html


def test_personal_finished_after_plan_cannot_be_moved(propose, office):
    from django.utils import timezone

    row = task(office.sara, "Booked")
    events = propose("Move my personal tasks to Website relaunch", where={"project": str(office.web.id)})
    row.done_at = timezone.now()
    row.save()
    assert states(confirm(office.sara, confirmed(events, anyway=True))) == [(1, "failed", "not_done")]
    assert not Issue.objects.filter(project=office.web).exists()


def test_unresolved_fields_do_not_clear_existing_values(propose, office):
    row = item(office.web, target_date=date(2027, 5, 1))
    events = propose(
        "Set WEB-1 high, due sometime soon and assign to Unknown",
        says=[{"do": "change", "on": [1], "priority": "high", "who": "Unknown", "due": "sometime soon"}],
    )
    [step] = of("step", events)
    assert step["fields"] == {"item_id": str(row.id), "priority": "high"}
    assert step["before"]["target_date"] == "2027-05-01" and step["before"]["assignee_ids"] == []
    amended = confirmed(events, fields={"assignee_ids": [str(office.lina.id)]})
    assert states(confirm(office.sara, amended)) == [(1, "done", None)]
    row.refresh_from_db()
    assert row.target_date == date(2027, 5, 1)
    assert row.issue_assignee.filter(assignee=office.lina).exists()


def test_cycle_module_parent_and_labels(propose, office):
    from plane.db.models import Cycle, CycleIssue, Module, ModuleIssue, Label

    web = office.web
    child, parent = item(web), item(web)
    cycle = Cycle.objects.create(name="Sprint", project=web, workspace=office.workspace, owned_by=office.sara)
    module = Module.objects.create(name="Launch", project=web, workspace=office.workspace)
    label = Label.objects.create(name="Later", project=web, workspace=office.workspace)
    events = propose(
        "Set WEB-1 under WEB-2 in cycle Sprint, module Launch, with the label Later",
        says=[{"do": "change", "on": [1], "under": 2, "cycle": "Sprint", "module": "Launch", "labels": ["+Later"]}],
    )
    assert states(confirm(office.sara, confirmed(events))) == [(1, "done", None)]
    child.refresh_from_db()
    assert child.parent == parent
    assert child.label_issue.filter(label=label).exists()
    assert CycleIssue.objects.filter(issue=child, cycle=cycle).exists()
    assert ModuleIssue.objects.filter(issue=child, module=module).exists()
    events = propose("Set WEB-2 under WEB-1", says=[{"do": "change", "on": [1], "under": 2}])
    assert states(confirm(office.sara, confirmed(events))) == [(1, "failed", "invalid")]


def test_explicit_personal_move_must_not_fall_back_to_open_project(propose, office, fake_ai):
    task(office.sara, "Van")
    events = propose("Move my personal tasks to Finance", where={"project": str(office.web.id)})
    assert of("error", events)[0]["code"] == "nothing_found"
    assert not of("step", events) and not fake_ai.requests
