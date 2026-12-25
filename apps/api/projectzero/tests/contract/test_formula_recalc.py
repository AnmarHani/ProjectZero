# SPDX-License-Identifier: AGPL-3.0-only

"""Contract tests for formula recalculation triggers, sub-items, errors, money, TODAY and races."""

import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.db import close_old_connections, connection, transaction
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from projectzero.core import calendar, jobs
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.ins import cards
from projectzero.items import changes, definitions, effort, formulas, query, values
from projectzero.items.field_models import FormulaDep, Value
from projectzero.proj import time_entries
from projectzero.proj.time_models import TimeEntry
from projectzero.tests.desk import both, caller
from projectzero.tests.give import ORG, give
from plane.db.models import Estimate, EstimatePoint, Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("formulas")]


@pytest.fixture
def web(workspace, make_user):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    todo = State.objects.create(name="Todo", group="unstarted", project=project, workspace=workspace, default=True)
    done = State.objects.create(name="Done", group="completed", project=project, workspace=workspace)
    cancelled = State.objects.create(name="Cancelled", group="cancelled", project=project, workspace=workspace)
    estimate = Estimate.objects.create(name="Points", project=project, workspace=workspace)
    points = {
        val: EstimatePoint.objects.create(estimate=estimate, project=project, workspace=workspace, key=key, value=val)
        for key, val in ((1, "2"), (2, "5"))
    }
    huda = make_user("huda@recalc.example.com")
    sara = make_user("sara@recalc.example.com")
    omar = make_user("omar@recalc.example.com")
    give(huda, "manager", {"project": project.id})
    give(sara, "editor", {"project": project.id})
    give(omar, "admin", ORG)
    return SimpleNamespace(
        workspace=workspace,
        project=project,
        place={"project": str(project.id)},
        todo=todo,
        done=done,
        cancelled=cancelled,
        points=points,
        huda=huda,
        sara=sara,
        omar=omar,
    )


def define(web, name, field_type="number", status=201, **body):
    response = caller(web.huda)("POST", "fields/", {"scope": web.place, "type": field_type, "name": both(name), **body})
    assert response.status_code == status, response.content
    return response.json()


def formula(web, name, source, status=201, **body):
    return define(web, name, "formula", status, config={"source": source}, **body)


def preview(web, item, source):
    response = caller(web.huda)(
        "POST", "formulas/check/", {"scope": web.place, "source": source, "sample_item": str(item.id)}
    )
    assert response.status_code == 200, response.content
    return response.json()["sample_result"]


def make_item(web, parent=None, **kwargs):
    return Issue.objects.create(
        name=kwargs.pop("name", "Item"),
        project=web.project,
        workspace=web.workspace,
        parent=parent,
        **kwargs,
    )


def put(user, item, payload):
    response = caller(user)("PUT", f"items/{item.id}/values/", payload)
    assert response.status_code == 200, response.content
    return response.json()["values"]


def stored(item, field_id):
    row = Value.objects.filter(issue=item, field_id=field_id).first()
    if row is None:
        return None, ""
    value = next(
        (
            candidate
            for candidate in (row.value_number, row.value_text, row.value_date, row.value_datetime, row.value_bool)
            if candidate is not None
        ),
        None,
    )
    return value, row.error


def run_jobs():
    Job.objects.filter(state="queued").update(run_at=timezone.now() - timedelta(seconds=1))
    jobs.run_due(seconds=30)
    assert not Job.objects.exclude(last_error="").exists(), list(Job.objects.values_list("kind", "last_error"))


def plane_patch(user, project, item, body):
    client = Client(raise_request_exception=False)
    client.force_login(user)
    response = client.patch(
        f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/issues/{item.id}/",
        data=json.dumps(body),
        content_type="application/json",
    )
    assert response.status_code in (200, 204), response.content
    return response.json() if response.content else None


def test_results_belong_to_the_chain_of_the_change_that_caused_them(web):
    """Otherwise a rule that hears of the result starts a new chain with every turn, and nothing stops it."""
    urgent = formula(web, "Urgent", '{Priority} = "urgent"')
    total = formula(web, "Total", "SUMCHILDREN({Time estimate})")
    parent = make_item(web)
    item = make_item(web, parent)
    run_jobs()
    chain_id, rule_id = uuid.uuid4(), uuid.uuid4()
    with transaction.atomic(), changes.chain(chain_id, 4, rule_id):
        Issue.objects.filter(id=item.id).update(priority="urgent")
        effort.put(web.sara, item, 60)
    heard = []
    changes.listen(heard.append)
    try:
        run_jobs()
    finally:
        changes.stop_listening(heard.append)
    told = {(change.issue_id, column) for change in heard for column in change.columns}
    assert {(item.id, f"field:{urgent['id']}"), (parent.id, f"field:{total['id']}")} <= told
    assert {(change.chain_id, change.depth, change.rule_id) for change in heard} == {(chain_id, 4, rule_id)}


def test_put_values_returns_chained_formulas_in_same_transaction(web):
    hours = define(web, "Hours")
    double = formula(web, "Double", "{Hours} * 2")
    quad = formula(web, "Quad", "{Double} * 2")
    item = make_item(web)
    answer = put(web.sara, item, {hours["id"]: "3"})
    assert answer[double["id"]] == "6"
    assert answer[quad["id"]] == "12"
    answer = put(web.sara, item, {hours["id"]: "5"})
    assert answer[double["id"]] == "10"
    assert answer[quad["id"]] == "20"


def test_plane_patch_target_date_updates_in_one_job_run(web):
    span = formula(web, "Span", "DAYS({Due date}, {Start date})")
    item = make_item(web, start_date=date(2027, 1, 3), target_date=date(2027, 1, 5))
    run_jobs()
    assert stored(item, span["id"]) == (Decimal(2), "")

    Job.objects.filter(kind="items.changed").delete()
    plane_patch(web.sara, web.project, item, {"target_date": "2027-01-10"})
    [change_job] = Job.objects.filter(kind="items.changed", state="queued", payload__issue=str(item.id))
    assert jobs.run_job(change_job.id)
    assert stored(item, span["id"]) == (Decimal(7), "")


def test_preview_and_saved_results_follow_the_organization_calendar(web):
    # Monday to Friday, with Monday 4 January off.
    calendar.update(
        web.omar,
        week_starts=0,
        working_days={0, 1, 2, 3, 4},
        holidays=[{"on": date(2027, 1, 4), "name": {"en": "Office closed"}}],
    )
    item = make_item(web, start_date=date(2027, 1, 3), target_date=date(2027, 1, 7))
    source = "WORKDAYS({Start date}, {Due date})"
    span = formula(web, "Span", source)
    first = formula(web, "Week beginning", "WEEKSTART({Due date})")
    next_day = formula(web, "Next day", "WORKDAY({Start date}, 1)")
    opening = formula(web, "Opening", 'ONWORKDAY({Start date}, "next")')
    sample = preview(web, item, source)
    formulas.recalculate(item.id)
    assert (sample["value"], stored(item, span["id"])) == ("3", (Decimal(3), ""))
    assert stored(item, first["id"]) == (date(2027, 1, 4), "")
    assert stored(item, next_day["id"]) == stored(item, opening["id"]) == (date(2027, 1, 5), "")


@pytest.mark.feature("time_tracking")
def test_logged_time_matches_preview_and_dashboard_after_manual_changes(web):
    Project.objects.filter(id=web.project.id).update(is_time_tracking_enabled=True)
    parent = make_item(web)
    item = make_item(web, parent)
    hours = formula(web, "Hours", "{Logged time}")
    minutes = formula(web, "Minutes", "{Hours} * 60")
    subtotal = formula(web, "Subtotal", "SUMCHILDREN({Hours})")
    run_jobs()

    def check(expected):
        assert preview(web, item, "{Logged time}")["value"] == expected
        assert stored(item, hours["id"]) == (Decimal(expected), "")
        assert stored(parent, subtotal["id"]) == (Decimal(expected), "")
        assert stored(item, minutes["id"]) == (Decimal(expected) * 60, "")
        spec = {"source": "work_items", "measures": [{"fn": "sum", "key": "logged_hours"}]}
        assert cards.compute("number", spec, web.sara.id)["total"]["values"] == [expected]

    check("0")
    entry = time_entries.add(web.sara, item.id, {"entry_date": "2025-01-01", "minutes": 90, "note": "Private"})
    check("1.5")
    time_entries.change(web.sara, entry["id"], {"minutes": 45})
    check("0.75")
    time_entries.change(web.sara, entry["id"], {"minutes": 1})
    check("0.016667")
    assert preview(web, item, "{Logged time} * 60")["value"] == "1"
    time_entries.delete(web.sara, entry["id"])
    check("0")


@pytest.mark.feature("workload")
def test_an_estimate_changes_results_and_the_totals_above_it(web):
    parent = make_item(web)
    item = make_item(web, parent)
    left = formula(web, "Left", "{Time estimate} - {Logged time}")
    total = formula(web, "Total", "SUMCHILDREN({Time estimate})")
    effort.change(web.sara, item.id, 390)
    assert preview(web, item, "{Time estimate}")["value"] == "6.5"
    assert stored(item, left["id"]) == stored(parent, total["id"]) == (Decimal("6.5"), "")
    effort.change(web.sara, item.id, None)
    assert stored(parent, total["id"])[0] in (None, Decimal(0))


@pytest.mark.feature("time_tracking")
def test_logged_time_counts_timers_only_when_stopped_or_settled(web):
    Project.objects.filter(id=web.project.id).update(is_time_tracking_enabled=True)
    item = make_item(web)
    hours = formula(web, "Hours", "{Logged time}")
    started = time_entries.start(web.sara, item.id)["entry"]
    second = time_entries.start(web.huda, item.id)["entry"]
    now = timezone.now()
    # Even an open timer carrying stale minutes cannot contribute.
    TimeEntry.objects.filter(id=started["id"]).update(started_at=now - timedelta(minutes=30), minutes=90)
    TimeEntry.objects.filter(id=second["id"]).update(started_at=now - timedelta(hours=13), minutes=60)
    time_entries.control(web.sara, "pause", {"entry_id": started["id"]})
    formulas.recalculate(item.id)
    assert stored(item, hours["id"]) == (Decimal(0), "")
    assert preview(web, item, "{Logged time}")["value"] == "0"

    time_entries.control(web.sara, "stop", {"entry_id": started["id"]})
    assert stored(item, hours["id"]) == (Decimal("0.5"), "")
    assert time_entries.settle(user_id=web.huda.id) == 1
    assert stored(item, hours["id"]) == (Decimal("12.5"), "")
    assert preview(web, item, "{Logged time}")["value"] == "12.5"


@pytest.mark.feature("time_tracking")
def test_logged_time_rolls_up_in_bulk_and_respects_project_access(web):
    Project.objects.filter(id=web.project.id).update(is_time_tracking_enabled=True)
    root = make_item(web)
    parent = make_item(web, root)
    child = make_item(web, parent)
    other = make_item(web, parent)
    private = Project.objects.create(name="Private", identifier="PRV", workspace=web.workspace, network=0)
    hidden = Issue.objects.create(name="Hidden", project=private, parent=parent, workspace=web.workspace)
    for item, minutes in ((hidden, 300), (other, 30), (parent, 15), (make_item(web), 240)):
        TimeEntry.objects.create(issue=item, user=web.huda, entry_date=date(2025, 1, 1), minutes=minutes)
    source = "SUMCHILDREN({Logged time})"
    total = formula(web, "Subtotals", source)
    grand = formula(web, "Grand", "SUMCHILDREN({Subtotals})")
    assert preview(web, hidden, "{Logged time}") is None
    assert preview(web, parent, source)["value"] == "0.5"

    # A parent can read logged time directly without a formula on the child.
    entry = time_entries.add(web.sara, child.id, {"entry_date": "2025-01-01", "minutes": 60})
    assert stored(parent, total["id"]) == (Decimal("1.5"), "")
    assert stored(root, grand["id"]) == (Decimal("1.5"), "")
    assert preview(web, parent, "{Logged time} + " + source)["value"] == "1.75"
    time_entries.delete(web.sara, entry["id"])
    assert stored(parent, total["id"]) == (Decimal("0.5"), "")
    assert stored(root, grand["id"]) == (Decimal("0.5"), "")


@pytest.mark.feature("time_tracking")
def test_only_formulas_reading_time_query_entries_and_only_once_for_children(web):
    parent = make_item(web)
    for _ in range(6):
        make_item(web, parent)
    formula(web, "Constant", "1")
    with CaptureQueriesContext(connection) as queries:
        formulas.recalculate(parent.id)
    assert not any("pz_proj_time_entry" in row["sql"] for row in queries)

    formula(web, "Hours", "{Logged time}")
    formula(web, "Seconds", "{Logged time} * 3600")
    formula(web, "Child hours", "SUMCHILDREN({Logged time})")
    with CaptureQueriesContext(connection) as queries:
        formulas.recalculate(parent.id)
    assert sum("pz_proj_time_entry" in row["sql"] for row in queries) == 2


@pytest.mark.feature("time_tracking")
@pytest.mark.django_db(transaction=True)
def test_queued_recalculation_holds_the_time_edit_lock_through_write(web, monkeypatch):
    item = make_item(web)
    hours = formula(web, "Hours", "{Logged time}")
    TimeEntry.objects.create(issue=item, user=web.sara, entry_date=date(2025, 1, 1), minutes=90)

    def can_lock_from_other_connection():
        try:
            with transaction.atomic():
                rows = Issue.objects.select_for_update(skip_locked=True, no_key=True)
                return rows.filter(id=item.id).first() is not None
        finally:
            connection.close()

    write = values.write_results
    with ThreadPoolExecutor(max_workers=1) as pool:

        def checked_write(issue_id, results):
            assert not pool.submit(can_lock_from_other_connection).result(timeout=10)
            return write(issue_id, results)

        monkeypatch.setattr(values, "write_results", checked_write)
        assert pool.submit(can_lock_from_other_connection).result(timeout=10)
        formulas._recalculate_job({"issue_ids": [str(item.id)]})
        assert pool.submit(can_lock_from_other_connection).result(timeout=10)

    assert stored(item, hours["id"]) == (Decimal("1.5"), "")


def test_a_batch_reads_the_calendar_once_and_only_when_needed(web, monkeypatch):
    original = calendar.working_week
    calls = 0

    def track_week():
        nonlocal calls
        calls += 1
        return original()

    monkeypatch.setattr(calendar, "working_week", track_week)
    item = make_item(web, start_date=date(2027, 1, 3))
    formula(web, "Tomorrow", 'DATEADD({Start date}, 1, "day")')
    formulas.recalculate(item.id)
    assert calls == 0

    formula(web, "Next day", "WORKDAY({Start date}, 1)")
    formula(web, "Week beginning", "WEEKSTART({Start date})")
    batch = formulas.Context()
    formulas.recalculate(item.id, batch)
    formulas.recalculate(make_item(web, start_date=date(2027, 1, 10)).id, batch)
    assert calls == 1


def test_bulk_update_of_20_items_recalculates_all_20(web):
    prio = formula(web, "Urgent", '{Priority} = "urgent"')
    est = formula(web, "Double est", "{Estimate} * 2")
    items = [make_item(web, priority="low", estimate_point=web.points["2"]) for _ in range(20)]
    run_jobs()
    assert all(stored(it, prio["id"]) == (False, "") and stored(it, est["id"]) == (Decimal(4), "") for it in items)

    for it in items:
        it.priority = "urgent"
        it.estimate_point = web.points["5"]
    Issue.objects.bulk_update(items, ["priority", "estimate_point"])
    run_jobs()
    assert all(stored(it, prio["id"]) == (True, "") and stored(it, est["id"]) == (Decimal(10), "") for it in items)


def test_sub_items_cascade_move_archive_and_delete(web):
    hours = define(web, "Hours")
    subtotal = formula(web, "Subtotal", "SUMCHILDREN({Hours})")
    grand = formula(web, "Grand", "SUMCHILDREN({Subtotal})")
    root = make_item(web, name="Root")
    parent_a = make_item(web, name="Parent A", parent=root)
    parent_b = make_item(web, name="Parent B")
    child_1 = make_item(web, name="Child 1", parent=parent_a)
    child_2 = make_item(web, name="Child 2", parent=parent_a)
    put(web.sara, child_1, {hours["id"]: "3"})
    put(web.sara, child_2, {hours["id"]: "4"})
    run_jobs()
    assert stored(parent_a, subtotal["id"]) == (Decimal(7), "")
    assert stored(root, grand["id"]) == (Decimal(7), "")

    # Moving child_1 from parent_a to parent_b updates both parents and root.
    Issue.objects.filter(id=child_1.id).update(parent=parent_b)
    run_jobs()
    assert stored(parent_a, subtotal["id"]) == (Decimal(4), "")
    assert stored(parent_b, subtotal["id"]) == (Decimal(3), "")
    assert stored(root, grand["id"]) == (Decimal(4), "")

    # Archiving child_2 lowers parent_a and root.
    Issue.objects.filter(id=child_2.id).update(archived_at=date(2027, 1, 2))
    run_jobs()
    assert stored(parent_a, subtotal["id"]) == (None, "")
    assert stored(root, grand["id"]) == (None, "")

    # Restoring child_2 and then soft-deleting lowers sum again.
    Issue.objects.filter(id=child_2.id).update(archived_at=None)
    run_jobs()
    assert stored(parent_a, subtotal["id"]) == (Decimal(4), "")
    Issue.objects.filter(id=child_2.id).update(deleted_at=timezone.now())
    run_jobs()
    assert stored(parent_a, subtotal["id"]) == (None, "")

    # Detaching child_1 lowers parent_b.
    Issue.objects.filter(id=child_1.id).update(parent=None)
    run_jobs()
    assert stored(parent_b, subtotal["id"]) == (None, "")


def test_parent_hard_delete_lowers_sum(web):
    hours = define(web, "Hours")
    subtotal = formula(web, "Subtotal", "SUMCHILDREN({Hours})")
    parent = make_item(web, name="Parent")
    child = make_item(web, name="Child", parent=parent)
    put(web.sara, child, {hours["id"]: "6"})
    run_jobs()
    assert stored(parent, subtotal["id"]) == (Decimal(6), "")

    Issue.all_objects.filter(id=child.id).delete()
    run_jobs()
    assert stored(parent, subtotal["id"]) == (None, "")


def test_parent_walk_stops_at_20_levels(web):
    subtotal = formula(web, "Sum", "0")
    patched = caller(web.huda)("PATCH", f"fields/{subtotal['id']}/", {"config": {"source": "SUMCHILDREN({Sum})"}})
    assert patched.status_code == 200, patched.content
    assert FormulaDep.objects.filter(formula_field=subtotal["id"], via_children=True).exists()
    top = make_item(web, name="Top")
    prev = top
    chain = [top]
    for idx in range(22):
        node = make_item(web, name=f"L{idx}", parent=prev)
        chain.append(node)
        prev = node
    # chain has 23 nodes (indices 0..22): hop 1 is chain[21], hop 20 is chain[2], chain[1] and chain[0] must stop.
    Job.objects.filter(kind__in=("items.changed", "items.recalculate", "items.formula_changed")).delete()
    Value.objects.create(issue=chain[22], field_id=subtotal["id"], computed=True, value_number=Decimal(1))
    Job.objects.filter(kind="items.changed").delete()
    formulas.later([chain[21].id], level=1)
    run_jobs()
    assert stored(chain[21], subtotal["id"]) == (Decimal(1), "")
    assert stored(chain[2], subtotal["id"]) == (Decimal(1), "")
    assert stored(chain[1], subtotal["id"]) == (None, "")
    assert stored(chain[0], subtotal["id"]) == (None, "")


def test_division_by_zero_filters_empty_and_excluded_from_dashboard_sum(web):
    num = define(web, "Num")
    den = define(web, "Den")
    rate = formula(web, "Rate", "{Num} / {Den}")
    good = make_item(web, name="Good")
    bad = make_item(web, name="Bad")
    put(web.sara, good, {num["id"]: "10", den["id"]: "2"})
    put(web.sara, bad, {num["id"]: "10", den["id"]: "0"})
    assert stored(good, rate["id"]) == (Decimal(5), "")
    assert stored(bad, rate["id"]) == (None, "divide_by_zero")

    key = f"customproperty_{rate['id']}"
    empty_qs, ignored = query.apply(
        Issue.objects.filter(project=web.project), {f"{key}__isnull": "true"}, web.sara.id, web.project.id
    )
    assert ignored == []
    assert list(empty_qs.values_list("name", flat=True)) == ["Bad"]

    res = cards.compute("number", {"source": "work_items", "measures": [{"fn": "sum", "key": key}]}, web.sara.id)
    assert res["error"] is None
    assert res["total"]["values"] == ["5"]
    assert res["total"]["empty_count"] == 1

    # A valid input later clears the error.
    put(web.sara, bad, {den["id"]: "5"})
    assert stored(bad, rate["id"]) == (Decimal(2), "")


def test_money_formula_rounding_and_mixed_currency_refusal(web):
    kwd = define(web, "KWD price", "money", config={"currency": "KWD"})
    usd = define(web, "USD price", "money", config={"currency": "USD"})
    kwd_tax = formula(web, "KWD tax", "{KWD price} * 1.15")
    kwd_half = formula(web, "KWD half", "{KWD price} * 0.5")
    usd_tax = formula(web, "USD tax", "{USD price} * 1.15")
    usd_half = formula(web, "USD half", "{USD price} * 0.5")
    item = make_item(web)
    put(web.sara, item, {kwd["id"]: "0.105", usd["id"]: "10.01"})
    assert stored(item, kwd_tax["id"]) == (Decimal("0.121"), "")
    assert stored(item, usd_tax["id"]) == (Decimal("11.51"), "")
    put(web.sara, item, {kwd["id"]: "0.001", usd["id"]: "0.01"})
    assert stored(item, kwd_half["id"]) == (Decimal("0.001"), "")
    assert stored(item, usd_half["id"]) == (Decimal("0.01"), "")

    refused = formula(web, "Mixed", "{KWD price} + {USD price}", status=422)
    assert [problem["code"] for problem in refused["details"]["problems"]] == ["mixed_currencies"]


def test_today_uses_riyadh_timezone_skips_closed_and_only_writes_changed(web, monkeypatch):
    settings = OrgSettings.get()
    settings.timezone = "Asia/Riyadh"
    settings.save(update_fields=["timezone"])
    monkeypatch.setattr(formulas.timezone, "now", lambda: datetime(2027, 1, 10, 23, 30, tzinfo=UTC))

    age = formula(web, "Age", "DAYS(TODAY(), {Start date})")
    open_changed = make_item(web, name="Open changed", state=web.todo, start_date=date(2027, 1, 9))
    open_same = make_item(web, name="Open same", state=web.todo, start_date=date(2027, 1, 10))
    closed = make_item(web, name="Closed", state=web.done, start_date=date(2027, 1, 9))
    Job.objects.filter(kind__in=("items.formula_changed", "items.changed")).delete()
    # Pre-seed open_same with its current result (1 day: 2027-01-11 - 2027-01-10 = 1).
    values.write_results(open_same.id, {age["id"]: ("number", Decimal(1), "")})
    before_updated = Value.objects.get(issue=open_same, field_id=age["id"]).updated_at

    run_jobs()
    assert stored(open_changed, age["id"]) == (Decimal(2), "")
    assert stored(open_same, age["id"]) == (Decimal(1), "")
    assert Value.objects.get(issue=open_same, field_id=age["id"]).updated_at == before_updated
    assert stored(closed, age["id"]) == (None, "")
    assert Job.objects.filter(kind="items.formulas_today", state="queued").count() == 1


def test_definition_change_batches_never_exceed_1000_items(web):
    hours = define(web, "Hours")
    double = formula(web, "Double", "{Hours} * 2")
    Job.objects.filter(kind__in=("items.changed", "items.formula_changed")).delete()

    bulk = [
        Issue(name=f"Item {idx}", project=web.project, workspace=web.workspace, state=web.todo) for idx in range(2_005)
    ]
    created = Issue.objects.bulk_create(bulk)
    Value.objects.bulk_create([Value(issue=it, field_id=hours["id"], value_number=Decimal(3)) for it in created])
    Job.objects.filter(kind="items.changed").delete()

    response = caller(web.huda)("PATCH", f"fields/{double['id']}/", {"config": {"source": "{Hours} * 3"}})
    assert response.status_code == 200, response.content
    seen_batches = []
    original = formulas._each

    def track(issue_ids, level=0):
        batch = list(issue_ids)
        seen_batches.append(len(batch))
        return original(batch, level=level)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(formulas, "_each", track)
        # Count the batches even on a busy worker where the first two can use a full job timeslice.
        assert jobs.run_local_batch(["items.formula_changed"], limit=4) == 3
        assert not Job.objects.exclude(last_error="").exists()

    assert seen_batches == [1_000, 1_000, 5]
    assert Value.objects.filter(field_id=double["id"], value_number=Decimal(9)).count() == 2_005


@pytest.mark.django_db(transaction=True)
def test_concurrent_saves_cannot_close_a_loop(workspace, make_user):
    project = Project.objects.create(name="Race", identifier="RCE", workspace=workspace, network=0)
    huda = make_user("race@example.com")
    give(huda, "manager", {"project": project.id})
    place = {"project": str(project.id)}
    field_a = definitions.create(huda, place, {"type": "formula", "name": both("A"), "config": {"source": "1"}})
    field_b = definitions.create(huda, place, {"type": "formula", "name": both("B"), "config": {"source": "1"}})

    barrier = threading.Barrier(2)
    outcomes = []

    def try_update(field, source):
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            definitions.update(huda, field, {"config": {"source": source}})
            outcomes.append("ok")
        except Exception as exc:
            outcomes.append(getattr(exc, "code", type(exc).__name__))
        finally:
            close_old_connections()

    first = threading.Thread(target=try_update, args=(field_a, "{B} + 1"))
    second = threading.Thread(target=try_update, args=(field_b, "{A} + 1"))
    first.start()
    second.start()
    first.join(timeout=15)
    second.join(timeout=15)

    assert sorted(outcomes) == ["invalid_field", "ok"], outcomes
