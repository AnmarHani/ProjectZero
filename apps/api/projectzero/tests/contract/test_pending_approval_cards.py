# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import csv
import io
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from projectzero.ins import cards, dashboard_pdf
from projectzero.req.models import Step
from projectzero.tests.desk import (  # noqa: F401
    as_if,
    ask_approval,
    asked,
    caller,
    desk,
    person,
    staff,
    step,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards")]

QUEUE = {"source": "pending_approvals", "measures": [{"fn": "count"}]}
DEPARTMENTS = QUEUE | {"group_by": {"key": "department"}}


@pytest.fixture
def shared(staff):  # noqa: F811
    huda, lina = staff["Huda"], staff["Lina"]
    owner, reader = caller(huda), caller(lina)
    dashboard = owner("POST", "dashboards/", {"name": {"en": "Approvals"}}).json()
    path = f"dashboards/{dashboard['id']}/"
    sharing = {"view": [person(lina)], "edit": []}
    assert owner("PATCH", path, {"sharing": sharing}).status_code == 200
    card = {"kind": "table", "spec": DEPARTMENTS, "layout": {"x": 0, "y": 0, "w": 6, "h": 4}}
    made = owner("POST", path + "cards/", card)
    assert made.status_code == 201, made.content
    return SimpleNamespace(
        huda=huda, lina=lina, owner=owner, reader=reader, path=path, card=f"{path}cards/{made.json()['id']}/"
    )


def test_only_the_current_approver_sees_the_assignment_in_shared_data_drill_and_exports(desk, shared, monkeypatch):  # noqa: F811
    first = step("Budget", person(shared.huda))
    request = ask_approval(desk, first, step("Security", person(shared.lina)))
    huda = asked(shared.huda, request)
    lina = asked(shared.lina, request, 2)
    reports = []

    def render(model):
        reports.append(model)
        return b"%PDF"

    monkeypatch.setattr(dashboard_pdf, "render", render)

    def check(call, assignment):
        count = int(assignment is not None)
        result = call("POST", shared.card + "data/", {}).json()
        assert result["total"]["values"] == [count]
        assert [row["key"] for row in result["groups"]] == ([str(desk.it.id)] if count else [])
        group = {"key": str(desk.it.id)}
        rows = call("POST", shared.card + "items/", {"group": group}).json()["results"]
        assert [row["id"] for row in rows] == ([str(assignment.id)] if count else [])
        if count:
            [row] = rows
            assert row["kind"] == "request" and row["pz"]["number"].startswith("IT-")
            assert row["pz"]["assignment"]["step"]["name"] == assignment.step.name_en
            assert row["pz"]["assignment"]["waiting_since"]
        response = call("GET", shared.card + "data.csv")
        exported = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        assert len(exported) == count + 2 and exported[-1][1] == str(count)
        assert call("GET", shared.path + "pdf/").status_code == 200
        table = reports[-1]["rows"][0]["widgets"][0]["body"]
        assert len(table["rows"]) == count

    def approve(call, assignment):
        response = call("POST", f"approvals/{assignment.id}/decide/", {"decision": "approve"})
        assert response.status_code == 200, response.content

    check(shared.owner, huda)
    check(shared.reader, None)
    approve(shared.owner, huda)
    check(shared.owner, None)
    check(shared.reader, lina)
    approve(shared.reader, lina)
    check(shared.reader, None)


def test_elapsed_hours_and_activation_dates_follow_the_filtered_queue(desk, shared, monkeypatch):  # noqa: F811
    now = datetime(2026, 1, 10, 12, tzinfo=UTC)
    monkeypatch.setattr(cards, "timezone", SimpleNamespace(now=lambda: now))
    ids = []
    for hours in (1.5, 25.5):
        request = ask_approval(desk, step("Review", person(shared.lina)))
        assignment = asked(shared.lina, request)
        Step.objects.of(request).filter(pk=assignment.step_id).update(activated_at=now - timedelta(hours=hours))
        ids.append(str(assignment.id))
    measures = [{"fn": fn, "key": "waiting_hours"} for fn in ("avg", "max")]
    spec = DEPARTMENTS | {"measures": measures, "filters": {"department__in": str(desk.it.id)}}
    result = shared.reader("POST", "dashboards/preview/", {"kind": "bar", "spec": spec}).json()
    assert [item["unit"] for item in result["measures"]] == ["hours", "hours"]
    assert result["total"]["values"] == ["13.5", "25.5"]
    assert result["groups"][0]["label"] == "IT"
    rows = shared.reader("POST", shared.card + "items/", {}).json()["results"]
    assert [row["id"] for row in rows] == ids[::-1]

    dates = {"waiting_since__range": "2026-01-09,2026-01-10"}
    assert shared.owner("PATCH", shared.path, {"filters": dates}).status_code == 200
    spec["group_by"] = {"key": "waiting_since", "bucket": "day"}
    assert shared.owner("PATCH", shared.card, {"spec": spec}).status_code == 200
    result = shared.reader("POST", shared.card + "data/", {}).json()
    assert {g["key"]: g["values"][0] for g in result["groups"]} == {"2026-01-09": "25.5", "2026-01-10": "1.5"}
    body = {"filters": {"waiting_since__gte": "2026-01-10"}}
    assert shared.reader("POST", shared.card + "data/", body).json()["total"]["values"] == ["1.5", "1.5"]
    page = shared.reader("POST", shared.card + "items/", body | {"group": {"key": "2026-01-09"}}).json()
    assert page["results"] == []
    other = {"filters": {"not": {"department__in": str(desk.it.id)}}}
    assert shared.reader("POST", shared.card + "data/", other).json()["total"]["values"] == [None, None]
    invalid = {"filters": {"waiting_since__gte": "bad-date"}}
    assert shared.reader("POST", shared.card + "data/", invalid).json()["error"]["code"] == "bad_spec"


def test_assignment_alone_cannot_reveal_an_unreadable_request(desk, shared):  # noqa: F811
    request = ask_approval(desk, step("Review", person(shared.lina)))
    assert shared.reader("POST", shared.card + "data/", {}).json()["total"]["values"] == [1]
    # Simulate a stale assignment on a request that is no longer visible to the approver.
    as_if(request, submitted_at=None)
    assert shared.reader("POST", shared.card + "data/", {}).json()["total"]["values"] == [0]
    assert shared.reader("POST", shared.card + "items/", {}).json()["results"] == []


def test_approval_step_queue_uses_recorded_deadlines_and_hides_unasked_or_inaccessible_steps(
    desk,  # noqa: F811
    shared,
    monkeypatch,
):
    now = timezone.now()
    waiting = step("Budget", person(shared.huda))
    upcoming = step("Private follow-up", person(shared.lina))
    reports = []
    monkeypatch.setattr(dashboard_pdf, "render", lambda model: reports.append(model) or b"%PDF")

    def active(reminder, deadline, *following):
        request = ask_approval(desk, waiting, *following)
        [row] = Step.objects.of(request).filter(state=Step.State.ACTIVE)
        Step.objects.of(request).filter(pk=row.pk).update(
            activated_at=now - timedelta(days=3),
            remind_at=now + timedelta(hours=reminder) if reminder is not None else None,
            escalate_at=now + timedelta(hours=deadline) if deadline is not None else None,
        )
        return request, str(row.pk)

    _late_request, late = active(-48, -1)
    _risk_request, risk = active(-1, 12, upcoming)
    _future_request, future = active(1, 2)
    hidden_request, hidden = active(-1, 12)
    as_if(hidden_request, submitted_at=None)
    _untargeted_request, untargeted = active(None, None)
    queue = {
        "source": "approval_steps",
        "filters": {"approval_state": "active"},
        "columns": ["ref", "name", "status", "due"],
    }
    updated = shared.owner("PATCH", shared.card, {"kind": "task_list", "spec": queue})
    assert updated.status_code == 200, updated.content
    page = shared.owner("POST", shared.card + "data/", {}).json()
    assert page["error"] is None, page
    assert page["total"]["values"] == [4]
    assert [row["id"] for row in page["rows"]] == [late, future, risk, untargeted]
    assert shared.reader("POST", shared.card + "data/", {}).json()["rows"] == []

    preview = shared.owner(
        "POST",
        "dashboards/preview/",
        {"kind": "number", "spec": {"source": "approval_steps", "measures": [{"fn": "count"}]}},
    ).json()
    assert preview["total"]["values"] == [4]

    risk_only = {"filters": {"approval_target_state__in": "at_risk,late"}}
    result = shared.owner("POST", shared.card + "items/", risk_only).json()
    assert [row["id"] for row in result["results"]] == [late, risk]
    assert [row["approval_step"]["target_state"] for row in result["results"]] == ["Overdue", "Reminder due"]
    assert all(row["kind"] == "request" and row["pz"]["number"].startswith("IT-") for row in result["results"])
    assert "Private follow-up" not in str(result) and hidden not in str(result)

    response = shared.owner("GET", shared.card + "data.csv")
    exported = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert len(exported) == 5
    assert [row[2] for row in exported[1:]] == ["Overdue", "Before reminder", "Reminder due", "No deadline"]
    assert shared.owner("GET", shared.path + "pdf/").status_code == 200
    assert len(reports[-1]["rows"][0]["widgets"][0]["body"]["rows"]) == 4
    assert shared.reader("GET", shared.path + "pdf/").status_code == 200
    assert reports[-1]["rows"][0]["widgets"][0]["body"]["rows"] == []


def test_approval_deadline_outcomes_total_uses_decisions_with_deadlines(desk, shared, monkeypatch):  # noqa: F811
    now = timezone.now()
    review = step("Review", person(shared.huda))
    expected = {}
    for index, delta in enumerate((-3, -1, 0, 4, None)):
        request = ask_approval(desk, review)
        assignment = asked(shared.huda, request)
        target = {"escalate_at": now + timedelta(hours=delta)} if delta is not None else {}
        Step.objects.of(request).filter(pk=assignment.step_id).update(activated_at=now - timedelta(days=2), **target)
        decision = "reject" if index == 0 else "approve"
        response = shared.owner(
            "POST", f"approvals/{assignment.id}/decide/", {"decision": decision, "comment": "Reviewed"}
        )
        assert response.status_code == 200, response.content
        if delta is not None:
            expected[str(assignment.step_id)] = "met" if delta > 0 else "missed"

    spec = {
        "source": "approval_steps",
        "measures": [{"fn": "count"}, {"fn": "avg", "key": "approval_elapsed_hours"}],
        "group_by": {"key": "approval_target_state"},
        "filters": {"approval_target_state__in": "met,missed"},
    }
    assert shared.owner("PATCH", shared.card, {"spec": spec}).status_code == 200
    result = shared.owner("POST", shared.card + "data/", {}).json()
    assert result["error"] is None, result
    assert result["total"]["count"] == 4
    assert result["total"]["values"][0] == 4
    assert 48 <= float(result["total"]["values"][1]) < 49
    assert {row["key"]: row["values"][0] for row in result["groups"]} == {"missed": 3, "met": 1}
    for key in ("met", "missed"):
        group = shared.owner("POST", shared.card + "items/", {"group": {"key": key}}).json()["results"]
        assert {row["id"] for row in group} == {step_id for step_id, result in expected.items() if result == key}

    csv_response = shared.owner("GET", shared.card + "data.csv")
    exported = list(csv.reader(io.StringIO(csv_response.content.decode("utf-8-sig"))))
    assert exported[-1][:2] == ["Total", "4"]
    reports = []
    monkeypatch.setattr(dashboard_pdf, "render", lambda model: reports.append(model) or b"%PDF")
    assert shared.owner("GET", shared.path + "pdf/").status_code == 200
    rows = reports[-1]["rows"][0]["widgets"][0]["body"]["rows"]
    assert rows[-1][:2] == ["Total", "4"]
