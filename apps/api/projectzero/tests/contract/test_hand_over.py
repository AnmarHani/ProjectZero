# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from django.db import connections
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.core.calendar import org_calendar
from projectzero.core.models import OrgSettings
from projectzero.org import changes, deactivation, teams
from projectzero.req import hand_over, jobs
from projectzero.req.models import Assignment, Decision, Step
from projectzero.req.service import decide
from projectzero.tests.desk import (  # noqa: F401
    again,
    ask_approval,
    asked,
    caller,
    desk,
    person,
    publish,
    refusal,
    send,
    staff,
    step,
    with_steps,
)
from projectzero.tests.give import ORG, give
from plane.db.models import IssueActivity, IssueAssignee, Notification, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("approvals")]


def budget(staff, *alternatives, hand_over=True):  # noqa: F811
    return step("Budget", person(staff["Adam"]), person(staff["Huda"])) | {
        "target": {"minutes": 480},
        "hand_over": hand_over,
        "alternative": list(alternatives),
    }


def late(request):
    Step.objects.of(request).update(escalate_at=timezone.now() - timedelta(minutes=5), remind_at=None)


def notices(request, phrase):
    return Notification.objects.filter(entity_identifier=request.pk, title__contains=phrase).values_list(
        "receiver_id", flat=True
    )


def test_cannot_hand_over_without_a_target(desk, staff):  # noqa: F811
    invalid = budget(staff) | {"target": None}
    saved = caller(desk.mona)("PATCH", f"request-types/{desk.laptop.id}/", {"draft": with_steps(invalid)})
    assert refusal(saved) == (422, "hand_over_needs_target")
    assert saved.json()["details"]["problems"] == [{"key": invalid["key"], "code": "hand_over_needs_target"}]


@pytest.mark.feature("approvals")
def test_time_target_counts_only_the_working_hours_of_the_organization(desk, staff, monkeypatch):  # noqa: F811
    OrgSettings.objects.update(timezone="UTC")
    calendar = org_calendar()
    calendar.timezone = "UTC"
    calendar.save()
    # Thursday, two hours before the end of the last working day of the week.
    monkeypatch.setattr(timezone, "now", lambda: datetime(2026, 12, 17, 15, tzinfo=UTC))
    request = ask_approval(desk, budget(staff))
    current = Step.objects.of(request).get()
    assert current.remind_at == datetime(2026, 12, 20, 11, tzinfo=UTC)
    assert current.escalate_at == datetime(2026, 12, 20, 15, tzinfo=UTC)
    # Friday is no working day, so nothing is late yet and nobody is reminded.
    monkeypatch.setattr(timezone, "now", lambda: datetime(2026, 12, 18, 15, tzinfo=UTC))
    jobs.check_step_targets()
    assert list(notices(request, "waits for your decision")) == []


@pytest.mark.feature("people")
def test_what_depends_on_a_person_who_leaves(desk, staff):  # noqa: F811
    huda = staff["Huda"]
    assert deactivation.totals(huda.id) == {"open_requests": 0, "pending_approvals": 0}
    request = ask_approval(desk, step("Budget", person(huda)))
    assert deactivation.totals(huda.id) == {"open_requests": 0, "pending_approvals": 1}
    decide.decide(huda, asked(huda, request).id, "approve")
    IssueAssignee.objects.create(
        issue_id=request.pk, assignee=huda, project=request.issue.project, workspace=request.issue.workspace
    )
    assert deactivation.totals(huda.id) == {"open_requests": 1, "pending_approvals": 0}


@pytest.mark.feature("approvals")
def test_reminder_once_to_those_still_waiting_and_no_automatic_decision(desk, staff, monkeypatch):  # noqa: F811
    monkeypatch.setattr(timezone, "now", lambda: datetime(2026, 12, 21, 10, tzinfo=UTC))
    request = ask_approval(desk, budget(staff, person(staff["Lina"]), hand_over=False))
    current = Step.objects.of(request).get()
    assert (current.remind_at, current.escalate_at) == hand_over.deadlines(current.activated_at, 480, org_calendar())
    decide.decide(staff["Adam"], asked(staff["Adam"], request).id, "approve")
    Step.objects.of(request).update(remind_at=timezone.now())
    jobs.check_step_targets()
    jobs.check_step_targets()
    assert list(notices(request, "waits for your decision")) == [staff["Huda"].id]
    late(request)
    for _ in range(10):
        jobs.check_step_targets()
    current.refresh_from_db()
    assert current.handed_over_at is None and current.state == "active"
    assert Decision.objects.of(request).count() == 1
    assert Assignment.objects.of(request).count() == 2
    assert AuditEntry.objects.filter(action="approval.step_late").count() == 1
    assert sorted(notices(request, "is late")) == sorted(
        u.id for u in (staff["Adam"], staff["Huda"], desk.sara, desk.mona)
    )
    row = caller(desk.sara)("GET", "me/requests/").json()["results"][0]["pz"]["step"]
    assert (row["target"]["state"], row["late_minutes"]) == ("late", 5)


@pytest.mark.feature("approvals")
def test_alternative_can_only_read_after_hand_over_and_can_complete_all(desk, staff):  # noqa: F811
    lina = staff["Lina"]
    request = ask_approval(desk, budget(staff, person(lina)))
    address = f"requests/{request.pk}/"
    call = caller(lina)
    assert call("GET", address).status_code == 404
    assert call("GET", "me/approvals/").json()["results"] == []
    late(request)
    jobs.check_step_targets()
    route = call("GET", address).json()["pz"]["route"][1]
    assert route["alternative"] == [{**person(lina), "label": "Lina"}]
    assert route["handed_over_at"] and route["progress"]["of"] == 2
    activity = IssueActivity.objects.get(issue_id=request.pk, field="approval.step_handed_over")
    assert activity.new_value == str(lina.id)
    assert [row["as"] for row in route["approvers"]] == ["approver", "approver", "alternative"]
    assert call("GET", "me/approvals/").json()["results"][0]["pz"]["assignment"]["as"] == "alternative"
    made = decide.decide(lina, asked(lina, request).id, "approve")
    assert set(made.also_counts_for) == {str(staff[name].id) for name in ("Huda", "Adam")}
    assert again(request).status.standard == "open"
    assert not Assignment.objects.of(request).filter(state="waiting").exists()


@pytest.mark.parametrize("names_requester", [False, True])
def test_managers_when_there_is_no_eligible_alternative(desk, staff, names_requester):  # noqa: F811
    alternatives = [person(desk.sara)] if names_requester else []
    request = ask_approval(desk, budget(staff, *alternatives))
    late(request)
    jobs.check_step_targets()
    assert asked(desk.mona, request).sources[0]["kind"] == "managers"
    assert not Assignment.objects.of(request).filter(approver=desk.sara).exists()
    decide.decide(staff["Huda"], asked(staff["Huda"], request).id, "approve")
    assert again(request).status.standard == "waiting_for_approval"
    decide.decide(staff["Adam"], asked(staff["Adam"], request).id, "approve")
    assert again(request).status.standard == "open"


def test_duplicate_alternative_never_widens_access_to_managers(desk, staff):  # noqa: F811
    request = ask_approval(desk, budget(staff, person(staff["Huda"])))
    late(request)
    jobs.check_step_targets()
    assert Assignment.objects.of(request).count() == 2
    assert not Assignment.objects.of(request).filter(approver=desk.mona).exists()


def test_old_keys_round_trip_as_a_target_with_hand_over_off(desk, staff):  # noqa: F811
    old = step("Budget", person(staff["Huda"])) | {"remind_after": 60, "escalate_after": 240}
    call = caller(desk.mona)
    address = f"request-types/{desk.laptop.id}/"
    saved = call("PATCH", address, {"draft": with_steps(old)})
    assert saved.status_code == 200, saved.content
    [shown] = saved.json()["draft"]["chain"]["steps"]
    assert shown["target"] == {"minutes": 240} and not shown["hand_over"]
    assert "remind_after" not in shown and "escalate_after" not in shown


def test_alternative_team_is_protected_and_precedes_fallback(desk, staff):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        team = teams.create(ch, name_en="Finance")
        teams.add_member(ch, team, staff["Lina"])
    form = with_steps(budget(staff, {"kind": "team", "id": str(team.id)}))
    request_type = publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])
    give(staff["Adam"], "admin", ORG)
    assert refusal(caller(staff["Adam"])("DELETE", f"teams/{team.id}/")) == (409, "team_in_use")
    User.objects.filter(id__in=[staff["Adam"].id, staff["Huda"].id]).update(is_active=False)
    request = send(desk.sara, request_type)
    assert Step.objects.of(request).get().flagged_fallback
    assert Assignment.objects.of(request).get().approver_id == staff["Lina"].id


def test_deactivation_follow_up_replaces_the_last_approver_once(desk, staff):  # noqa: F811
    huda = staff["Huda"]
    request = ask_approval(desk, step("Budget", person(huda)) | {"alternative": [person(staff["Lina"])]})
    User.objects.filter(id=huda.id).update(is_active=False)
    jobs.replace_departed(str(huda.id))
    jobs.replace_departed(str(huda.id))
    assert asked(huda, request).state == "removed"
    assert asked(staff["Lina"], request).state == "waiting"
    assert Notification.objects.filter(entity_identifier=request.pk, receiver=staff["Lina"]).count() == 1


def only_huda(desk, staff):  # noqa: F811
    """A type that only Huda approves, and she has left."""
    type = publish(desk.mona, desk.it, form=with_steps(step("Budget", person(staff["Huda"]))))
    User.objects.filter(id=staff["Huda"].id).update(is_active=False)
    return type


def test_a_blocked_step_goes_on_once_somebody_can_decide(desk, staff):  # noqa: F811
    type, huda = only_huda(desk, staff), staff["Huda"]
    User.objects.filter(id=desk.mona.id).update(is_active=False)
    request = send(desk.sara, type)
    assert request.blocked
    jobs.check_step_targets()
    assert again(request).blocked
    assert not Assignment.objects.of(request).filter(state="waiting").exists()
    User.objects.filter(id=huda.id).update(is_active=True)
    jobs.check_step_targets()
    jobs.check_step_targets()
    assert not again(request).blocked
    assert asked(huda, request).state == "waiting"
    assert list(notices(request, "Waiting for approval")) == [huda.id]
    current = Step.objects.of(request).get()
    assert (current.flagged_fallback, current.blocked_notice_at) == (False, None)


def test_the_department_hears_of_a_step_blocked_for_a_day(desk, staff):  # noqa: F811
    # Mona manages the department, and nobody decides on what they ask for themselves.
    request = send(desk.mona, only_huda(desk, staff))
    assert request.blocked
    jobs.check_step_targets()
    assert list(notices(request, "waited a day")) == []
    Step.objects.of(request).update(blocked_notice_at=timezone.now())
    jobs.check_step_targets()
    jobs.check_step_targets()
    assert list(notices(request, "waited a day")) == [desk.mona.id]
    assert again(request).blocked


@pytest.mark.django_db(transaction=True)
def test_two_workers_hand_the_step_over_only_once(desk, staff, monkeypatch):  # noqa: F811
    request = ask_approval(desk, budget(staff, person(staff["Lina"])))
    late(request)
    lock = jobs._locked_step
    barrier = Barrier(2, timeout=15)

    def together(*args):
        barrier.wait()
        return lock(*args)

    def run():
        try:
            jobs.check_step_targets()
        finally:
            connections.close_all()

    monkeypatch.setattr(jobs, "_locked_step", together)
    with ThreadPoolExecutor(2) as pool:
        for future in [pool.submit(run), pool.submit(run)]:
            future.result()
    assert Assignment.objects.of(request).count() == 3
    assert list(notices(request, "was handed over")) == [staff["Lina"].id]
    assert AuditEntry.objects.filter(action="approval.step_handed_over").count() == 1
