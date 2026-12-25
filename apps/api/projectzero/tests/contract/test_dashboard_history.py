# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Known daily snapshots independently checked against recorded status and membership transitions."""

import json
from datetime import timedelta
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest
from django.db import transaction
from django.utils import timezone

from projectzero.core.models import OrgSettings
from projectzero.ins import cards, csv, dashboard_pdf, drill
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.ins.history_models import CycleDay, CycleInterval, HistoryStart, StatusInterval
from projectzero.tests.desk import caller
from projectzero.tests.give import give, lend, take
from plane.db.models import Cycle, CycleIssue, Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards")]

CYCLES = {
    "source": "cycle_history",
    "group_by": {"key": "snapshot_day", "bucket": "day"},
    "measures": [{"fn": "count"}, {"fn": "sum", "key": "completed_days"}],
}
STATUS = {
    "source": "status_history",
    "group_by": {"key": "state_id"},
    "measures": [{"fn": "sum", "key": "status_hours"}],
}


@pytest.fixture
def org(workspace, make_user):
    viewer = make_user("history-reader@example.com", language="en")
    other = make_user("history-other@example.com", language="ar")
    project = Project.objects.create(name="Recorded", identifier="REC", workspace=workspace, network=0)
    grant = give(viewer, "editor", {"project": project.id})
    todo = State.objects.create(project=project, name="To do", group="unstarted", default=True, color="#60646C")
    done = State.objects.create(project=project, name="Finished", group="completed", color="#390")
    item = Issue.objects.create(project=project, name="Read the manual", state=todo)
    first, second = [Cycle.objects.create(name=name, project=project, owned_by=viewer) for name in ("First", "Next")]
    link = CycleIssue.objects.create(project=project, issue=item, cycle=first)
    # Transaction tests elsewhere in this suite flush the installation snapshot alongside every other table.
    if not HistoryStart.objects.exists():
        HistoryStart.objects.create(started_at=StatusInterval.objects.get(issue=item).entered_at)
    org = OrgSettings.get()
    org.timezone = "UTC"
    org.save()
    return SimpleNamespace(
        viewer=viewer,
        other=other,
        grant=grant,
        project=project,
        todo=todo,
        done=done,
        item=item,
        link=link,
        first=first,
        second=second,
    )


def test_snapshot_replay_transfers_and_reopens(org):
    # Capture real changes, including writers which bypass Issue.save(), then position the observations on known days.
    item = Issue.objects.filter(pk=org.item.pk)
    membership = CycleIssue.objects.filter(pk=org.link.pk)
    item.update(state=org.done)
    membership.update(cycle=org.second)
    item.update(state=org.todo)
    periods = list(StatusInterval.objects.filter(issue=org.item).order_by("entered_at"))
    links = list(CycleInterval.objects.filter(issue=org.item).order_by("entered_at"))
    assert [row.completed for row in periods] == [False, True, False]
    assert [row.cycle_id for row in links] == [org.first.pk, org.second.pk]
    assert periods[0].left_at == periods[1].entered_at
    assert periods[1].left_at == periods[2].entered_at
    assert links[0].left_at == links[1].entered_at
    today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=3)
    HistoryStart.objects.all().update(started_at=start)
    for row, begin, end in zip(periods, [0, 1, 3], [1, 3, None], strict=True):
        StatusInterval.objects.filter(pk=row.pk).update(
            entered_at=start + timedelta(days=begin), left_at=start + timedelta(days=end) if end else None
        )
    CycleInterval.objects.filter(pk=links[0].pk).update(entered_at=start, left_at=start + timedelta(days=2))
    CycleInterval.objects.filter(pk=links[1].pk).update(entered_at=start + timedelta(days=2))
    snapshots = CycleDay.objects.filter(issue=org.item).order_by("snapshot_day").values_list("cycle_id", "completed")
    assert list(snapshots) == [
        (org.first.pk, False),
        (org.first.pk, True),
        (org.second.pk, True),
        (org.second.pk, False),
    ]
    result = cards.compute("line", CYCLES, org.viewer.pk)
    assert result["history"]["first_day"] == start.date().isoformat()
    assert [r["values"] for r in result["groups"]] == [[1, "0"], [1, "1"], [1, "1"], [1, "0"]]
    older = cards.compute("line", CYCLES, org.viewer.pk, {"cycle_id": str(org.first.pk)})
    assert [r["values"] for r in older["groups"]] == [[1, "0"], [1, "1"], [0, "0"], [0, "0"]]
    early = {"snapshot_day__lte": (start.date() - timedelta(days=1)).isoformat()}
    assert cards.compute("line", CYCLES, org.viewer.pk, early)["error"]["code"] == "history_unavailable"
    span = {"snapshot_day__relative": "past:29:d"}
    assert cards.compute("line", CYCLES, org.viewer.pk, span)["groups"] == result["groups"]
    drill_day = drill.list_items("line", CYCLES, org.viewer.pk, group={"key": result["groups"][1]["key"]})
    assert [(row["issue_id"], row["completed"]) for row in drill_day["results"]] == [(org.item.pk, True)]
    time = cards.compute("bar", STATUS, org.viewer.pk)
    assert {r["label"]: r["values"] for r in time["groups"]}["Finished"] == ["48"]
    assert time["total"]["count"] == 3


def test_atomic_and_bulk_updates_do_not_create_phantom_transitions(org):
    with transaction.atomic():
        Issue.objects.filter(pk=org.item.pk).update(state=org.done)
        CycleIssue.objects.filter(pk=org.link.pk).update(deleted_at=timezone.now())
        transaction.set_rollback(True)
    Issue.objects.filter(pk=org.item.pk).update(name="Renamed", state=org.todo)
    assert StatusInterval.objects.filter(issue=org.item).count() == 1
    assert CycleInterval.objects.filter(issue=org.item, left_at=None).count() == 1
    State.objects.filter(pk=org.todo.pk).update(group="completed")
    assert CycleDay.objects.get(issue=org.item).completed
    CycleIssue.objects.filter(pk=org.link.pk).update(deleted_at=timezone.now())
    assert not CycleDay.objects.filter(issue=org.item).exists()
    assert CycleInterval.objects.get(issue=org.item).left_at is not None
    assert cards.compute("line", CYCLES, org.viewer.pk)["total"]["count"] == 0


def test_history_visibility_drill_csv_pdf_and_revocation(org):
    report = Dashboard.objects.create(owner=org.other, name_en="My report")
    spec = CYCLES | {"group_by": {"key": "cycle_id"}}
    card = Card.objects.create(
        dashboard=report, title="Scope", kind="table", spec=spec, layout={"x": 0, "y": 0, "w": 6, "h": 4}
    )
    download = f"dashboards/{report.pk}/cards/{card.pk}/data.csv"
    call = caller(org.other)
    lend(org.other, org.item.pk)
    hidden = call("GET", download)
    assert hidden.status_code == 200
    assert b"First" not in hidden.content
    assert drill.list_items("bar", STATUS, org.other.pk)["results"] == []
    granted = give(org.other, "editor", {"project": org.project.pk})
    visible = call("GET", download).content.decode("utf-8-sig")
    assert "First" in visible and "بدأ التسجيل" in visible
    assert "First" in str(dashboard_pdf.build(org.other, report, size="A4", orientation="portrait", filters={}))
    take(granted)
    assert b"First" not in call("GET", download).content
    assert "First" not in str(dashboard_pdf.build(org.other, report, size="A4", orientation="portrait", filters={}))
    assert not drill.list_items("table", spec, org.other.pk, group={"key": str(org.first.pk)})["results"]
    assert cards.compute("bar", STATUS, org.other.pk)["total"]["count"] == 0
    assert cards.compute("bar", STATUS, org.viewer.pk)["total"]["count"] == 1
    Issue.objects.filter(pk=org.item.pk).update(deleted_at=timezone.now())
    assert cards.compute("bar", STATUS, org.viewer.pk)["total"]["count"] == 0
    assert cards.compute("line", CYCLES, org.viewer.pk)["total"]["count"] == 0


def test_missing_coverage_differs_from_empty_and_incomplete_comparisons(org):
    empty = cards.compute("line", CYCLES, org.other.pk)
    assert empty["error"] is None and empty["total"]["count"] == 0
    assert empty["history"]["note"] in csv.render(empty, "ar").decode("utf-8-sig")
    comparison = {**CYCLES, "compare": {"days": 7, "date_key": "snapshot_day"}}
    del comparison["group_by"]
    assert cards.compute("number", comparison, org.viewer.pk)["error"]["code"] == "history_unavailable"
    HistoryStart.objects.all().delete()
    for kind, spec in (("line", CYCLES), ("bar", STATUS)):
        result = cards.compute(kind, spec, org.viewer.pk)
        assert result["error"]["code"] == "history_unavailable"
        assert result["total"] is None
        assert drill.list_items(kind, spec, org.viewer.pk)["results"] == []


@pytest.mark.parametrize("kind, spec, key", [("line", CYCLES, "snapshot_day"), ("bar", STATUS, "entered_at")])
def test_history_exclusions_and_alternatives_distinguish_unrecorded_and_empty_days(org, kind, spec, key):
    now = timezone.now()
    HistoryStart.objects.update(started_at=now - timedelta(days=2))
    today, empty, first, early, older = [(now.date() - timedelta(days=n)).isoformat() for n in range(5)]
    for filters in (
        {"or": [{key: early}, {key: older}]},
        {"NOT": {key + "__gte": first}},
        {"and": [{"or": [{key: today}, {key: early}]}, {"not": {key: today}}]},
        {"or": [{key: early}, {key + "__isnull": True}]},
    ):
        result = cards.compute(kind, spec, org.viewer.pk, filters)
        assert result["error"]["code"] == "history_unavailable", filters
        assert result["total"] is None
        drill_result = drill.list_items(kind, spec, org.viewer.pk, filters)
        assert drill_result["error"]["code"] == "history_unavailable" and not drill_result["results"]

    mixed = {"or": [{key: early}, {key: empty}]}
    result = cards.compute(kind, spec, org.viewer.pk, mixed)
    assert result["error"] is None and result["total"]["count"] == 0
    assert result["history"]["first_day"] == first
    assert drill.list_items(kind, spec, org.viewer.pk, mixed)["error"] is None
    # The negated project condition can match a row today, independently of the date in its branch.
    filters = {"not": {key + "__gte": first, "project_id__in": str(org.project.id)}}
    result = cards.compute(kind, spec, org.viewer.pk, filters)
    assert result["error"] is None and result["total"]["count"] == 0


def test_cycle_history_fills_only_selected_recorded_days_and_checks_the_drilled_day(org):
    now = timezone.now()
    HistoryStart.objects.update(started_at=now - timedelta(days=2))
    today, first, early = [(now.date() - timedelta(days=n)).isoformat() for n in (0, 2, 3)]
    filters = {"OR": [{"snapshot_day": d} for d in (early, first, today)]}
    result = cards.compute("line", CYCLES, org.viewer.pk, filters)
    assert [(row["key"], row["values"]) for row in result["groups"]] == [(first, [0, "0"]), (today, [1, "0"])]
    old = drill.list_items("line", CYCLES, org.viewer.pk, filters, group={"key": early})
    assert old["error"]["code"] == "history_unavailable"
    recorded = drill.list_items("line", CYCLES, org.viewer.pk, filters, group={"key": first})
    assert recorded["error"] is None and not recorded["results"]


def test_card_dashboard_and_visit_filters_share_history_coverage_in_data_drill_and_exports(org):
    now = timezone.now()
    HistoryStart.objects.update(started_at=now - timedelta(days=2))
    today, yesterday, early = [(now.date() - timedelta(days=n)).isoformat() for n in (0, 1, 3)]
    selection = {"or": [{"snapshot_day": d} for d in (early, yesterday, today)]}
    board = Dashboard.objects.create(
        owner=org.viewer, name_en="Cycle history", filters={"not": {"snapshot_day": today}}
    )
    card = board.cards.create(
        title="Scope", kind="line", spec=CYCLES | {"filters": selection}, layout={"x": 0, "y": 0, "w": 6, "h": 4}
    )
    root = f"dashboards/{board.pk}/cards/{card.pk}/"
    call = caller(org.viewer)
    assert call("POST", root + "data/", {}).json()["total"]["count"] == 0
    visit = {"not": {"snapshot_day": yesterday}}
    data = call("POST", root + "data/", {"filters": visit}).json()
    assert data["error"]["code"] == "history_unavailable" and data["total"] is None
    items = call("POST", root + "items/", {"filters": visit}).json()
    assert items["error"] == data["error"] and not items["results"]
    download = call("GET", root + "data.csv?" + urlencode({"filters": json.dumps(visit)}))
    assert download.status_code == 409 and download.json()["code"] == data["error"]["code"]
    model = dashboard_pdf.build(
        org.viewer, board, size="A4", orientation="portrait", filters={"and": [board.filters, visit]}
    )
    assert model["rows"][0]["widgets"][0]["body"] == {"kind": "message", "text": data["error"]["message"]}


def test_installation_snapshot_starts_now_not_at_the_parent_creation_dates(org):
    """Exercise the migration SQL in the isolated test transaction, including its reverse and re-install."""
    from django.db import connection

    from projectzero.org.guards import apply_sql, revert_sql

    with connection.schema_editor() as editor:
        revert_sql(editor, "history")
        Issue.objects.filter(pk=org.item.pk).update(created_at=timezone.now() - timedelta(days=70), state=org.done)
        before = timezone.now()
        apply_sql(editor, "history")
    start = HistoryStart.objects.get().started_at
    status = StatusInterval.objects.get(issue=org.item)
    membership = CycleInterval.objects.get(issue=org.item)
    assert start >= before
    assert status.entered_at == start == membership.entered_at
    assert status.completed
    assert CycleDay.objects.get(issue=org.item).completed
    Issue.objects.filter(pk=org.item.pk).update(state=org.todo)
    assert not CycleDay.objects.get(issue=org.item).completed


def test_hidden_parent_fields_cannot_be_measured_or_used_to_probe_history(org):
    from projectzero.items.field_models import Field, FieldRole
    from projectzero.org import roles

    field = Field.objects.create(scope_type="project", project=org.project, type="number", name_en="Private cost")
    FieldRole.objects.create(field=field, role=roles.builtin("manager"), can_view=True)
    key = f"customproperty_{field.id}"
    hidden = {f"{key}__exact": "900"}
    for base in (CYCLES, STATUS):
        invalid = base | {"measures": [{"fn": "sum", "key": key}]}
        assert cards.compute("bar", invalid, org.viewer.id)["error"]["code"] == "bad_spec"
        result = cards.compute("bar", base, org.viewer.id, hidden)
        assert result["ignored"] == list(hidden)
        assert result["total"]["count"] == 1
        assert "Private cost" not in str(result)


def test_local_midnight_and_cycle_restriction(org):
    settings = OrgSettings.get()
    settings.timezone = "Asia/Riyadh"
    settings.save()
    yesterday = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=2)
    HistoryStart.objects.all().update(started_at=yesterday)
    StatusInterval.objects.filter(issue=org.item).update(entered_at=yesterday)
    # In Riyadh this is after midnight on the following day.
    CycleInterval.objects.filter(issue=org.item).update(entered_at=yesterday + timedelta(hours=22))
    selected = {"and": [{"project_id__in": str(org.project.id)}, {"cycle_id__in": str(org.first.id)}]}
    result = cards.compute("line", CYCLES, org.viewer.pk, selected)
    assert result["groups"][0]["values"] == [0, "0"]
    assert result["groups"][1]["values"] == [1, "0"]
    assert "Asia/Riyadh" in result["history"]["note"]
