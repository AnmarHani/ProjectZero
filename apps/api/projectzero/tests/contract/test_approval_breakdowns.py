# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.core.permissions import DEPT_REQUESTS_READ_ALL
from projectzero.ins import cards, drill
from projectzero.org import changes, departments, teams
from projectzero.req.models import Step
from projectzero.tests.desk import ask_approval, asked, as_if, caller, desk, person, send, staff, step  # noqa: F401
from projectzero.tests.give import ORG, give, take

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards")]


def grouped(source, key, *measures):
    return {"source": source, "group_by": {"key": key}, "measures": list(measures) or [{"fn": "count"}]}


def breakdown(spec, viewer):
    result = cards.compute("table", spec, viewer.id)
    assert result["error"] is None, result
    return {row["key"]: row for row in result["groups"]}


def details(spec, viewer, key):
    result = drill.list_items("table", spec, viewer.id, group={"key": key})
    assert result["error"] is None, result
    return result["results"]


def decision(person, request, answer, number=1):
    assignment = asked(person, request, number)
    response = caller(person)("POST", f"approvals/{assignment.id}/decide/", {"decision": answer, "comment": "Reviewed"})
    assert response.status_code == 200, response.content
    return assignment.step_id


def test_request_approval_outcome_and_duration_follow_only_the_current_cycle(desk, staff):  # noqa: F811
    approver = staff["Lina"]
    review = step("Budget", person(approver))
    sign_off = step("Sign-off", person(approver))
    approved = ask_approval(desk, review, sign_off)
    now = timezone.now()
    Step.objects.of(approved).filter(number=1).update(
        activated_at=now - timedelta(hours=9), escalate_at=now - timedelta(hours=1)
    )
    decision(approver, approved, "approve")
    Step.objects.of(approved).filter(number=2).update(escalate_at=now + timedelta(hours=1))
    decision(approver, approved, "approve", number=2)

    revised = ask_approval(desk, review)
    Step.objects.of(revised).filter(number=1).update(escalate_at=now - timedelta(hours=1))
    decision(approver, revised, "send_back")
    outcome = grouped("requests", "approval_outcome")
    assert set(breakdown(outcome, desk.sara)) == {"approved", "sent_back"}
    submitted = caller(desk.sara)("POST", f"requests/{revised.pk}/resubmit/", {})
    assert submitted.status_code == 200, submitted.content
    waiting = ask_approval(desk, review)
    Step.objects.of(waiting).filter(number=1).update(escalate_at=now - timedelta(hours=1))
    rejected = ask_approval(desk, review)
    decision(approver, rejected, "reject")
    untouched = send(desk.sara, desk.laptop)

    elapsed = grouped(
        "requests", "approval_outcome", {"fn": "avg", "key": "approval_hours"}, {"fn": "sum", "key": "step_late"}
    )
    groups = breakdown(elapsed, desk.sara)
    assert set(groups) == {"approved", "pending", "rejected", None}
    assert 9 <= float(groups["approved"]["values"][0]) < 9.1
    assert groups["approved"]["values"][1] == "1"
    assert groups["pending"]["values"] == [None, "1"]
    assert groups[None]["values"] == [None, "0"]
    assert {row["id"] for row in details(elapsed, desk.sara, "pending")} == {waiting.pk, revised.pk}
    assert [row["id"] for row in details(elapsed, desk.sara, None)] == [untouched.pk]
    assert set(breakdown(outcome, desk.omar)) == {"approved", None}

    steps = grouped("approval_steps", "approval_target_state", {"fn": "sum", "key": "late_steps"})
    overdue = breakdown(steps, desk.mona)
    assert overdue["late"]["values"] == ["1"]
    assert overdue["missed"]["values"] == ["2"]
    assert overdue["met"]["values"] == ["0"]


def test_step_people_need_read_all_for_every_request_and_department_visibility(desk, staff, workspace, make_user):  # noqa: F811
    lina, huda, adam = (staff[key] for key in ("Lina", "Huda", "Adam"))
    with changes.change(workspace.owner) as ch:
        payroll = departments.create(ch, code="PAY", name_en="Private payroll")
        departments.join(ch, desk.it, lina)
        departments.join(ch, desk.it, huda)
        departments.join(ch, payroll, lina)
    approval = ask_approval(desk, step("None", person(lina), person(huda)), step("Future clearance", person(adam)))
    separate = ask_approval(desk, step("Separate", person(adam)))
    hidden = ask_approval(desk, step("Hidden", person(lina)))
    as_if(hidden, submitted_at=None)
    limited_manager = give(adam, [DEPT_REQUESTS_READ_ALL], {"type": approval.type_id})
    admin = make_user("dashboard-admin@example.com")
    give(admin, "admin", ORG)
    first = asked(lina, approval).step_id

    names = grouped("approval_steps", "approval_step_name")
    known = breakdown(names, desk.sara)
    assert {row["label"] for row in known.values()} == {"None", "Separate"}
    name_key = next(key for key, row in known.items() if row["label"] == "None")
    assert name_key is not None and name_key != "None"
    assert [row["id"] for row in details(names, desk.sara, name_key)] == [first]
    assert details(names, admin, name_key) == []

    approvers = grouped("approval_steps", "approver")
    assert set(breakdown(approvers, desk.mona)) == {str(lina.pk), str(huda.pk), str(adam.pk)}
    assert set(breakdown(approvers, adam)) == {str(lina.pk), str(huda.pk)}
    assert breakdown(approvers, desk.sara) == {}
    assert breakdown(approvers, admin) == {}
    assert [row["id"] for row in details(approvers, adam, str(lina.pk))] == [first]
    assert details(approvers, adam, str(adam.pk)) == []
    assert details(approvers, desk.sara, str(lina.pk)) == []
    assert [row["id"] for row in details(approvers, desk.mona, str(adam.pk))] == [asked(adam, separate).step_id]

    units = grouped("approval_steps", "approver_department")
    assert {key: row["values"] for key, row in breakdown(units, desk.mona).items()} == {str(desk.it.pk): [1]}
    assert [row["id"] for row in details(units, desk.mona, str(desk.it.pk))] == [first]
    assert details(units, desk.mona, str(payroll.pk)) == []
    assert breakdown(units, desk.sara) == {}
    take(limited_manager)
    assert breakdown(approvers, adam) == {}
    assert details(approvers, adam, str(lina.pk)) == []


def test_assigned_team_group_and_drill_respect_the_team_directory(desk, workspace):  # noqa: F811
    with changes.change(workspace.owner) as ch:
        assigned = teams.create(ch, name_en="Device support", department=desk.it)
        requester_team = teams.create(ch, name_en="Requester team")
        teams.add_member(ch, requester_team, desk.sara)
    give([{"kind": "team", "id": assigned.pk}], "resolver", {"type": desk.laptop.id})
    request = send(desk.sara, desk.laptop)
    response = caller(desk.mona)("POST", f"requests/{request.pk}/give-to-team/", {"team": str(assigned.pk)})
    assert response.status_code == 200, response.content
    by_team = grouped("requests", "team")
    assert set(breakdown(by_team, desk.mona)) == {str(assigned.pk)}
    assert details(by_team, desk.mona, str(assigned.pk))[0]["pz"]["team"]["id"] == assigned.pk
    assert set(breakdown(by_team, desk.sara)) == {None}
    assert details(by_team, desk.sara, str(assigned.pk)) == []
    assert details(by_team, desk.sara, None)[0]["pz"]["team"] is None

    with changes.change(desk.mona) as ch:
        teams.add_member(ch, assigned, desk.sara)
    assert set(breakdown(by_team, desk.sara)) == {str(assigned.pk)}
    with changes.change(workspace.owner) as ch:
        teams.remove_member(ch, assigned, desk.sara)
    assert details(by_team, desk.sara, str(assigned.pk)) == []
