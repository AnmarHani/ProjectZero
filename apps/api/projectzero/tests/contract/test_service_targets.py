# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import UTC, date, datetime, timedelta
from importlib import import_module

import pytest
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.utils import timezone

from projectzero.core.calendar import org_calendar
from projectzero.core.calendar_models import Calendar, Holiday
from projectzero.core.permissions import DEPT_TYPES_MANAGE
from projectzero.org import changes
from projectzero.req import service
from projectzero.req.models import Request, Status, Target
from projectzero.req.jobs import check_step_targets
from projectzero.req.service import comments, decide, lifecycle
from projectzero.tests.desk import (  # noqa: F401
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
from projectzero.tests.give import give, lend, take
from plane.db.models import Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("service_targets")]

LIMITS = {"none": {"response": 20, "resolution": 60}, "high": {"response": 10, "resolution": 45}}


def monday(hour, minute=0, second=0):
    return datetime(2026, 12, 21, hour, minute, second, tzinfo=UTC)


@pytest.fixture
def at(desk, monkeypatch):  # noqa: F811
    calendar = Calendar.objects.create(name_en="Desk", timezone="UTC", week=[[["09:00", "17:00"]]] * 5 + [[], []])
    Holiday.objects.create(calendar=calendar, name_en="Holiday", on_date=date(2026, 12, 22))
    desk.it.calendar_id = calendar.id
    with changes.automatic():
        desk.it.save(update_fields=["calendar_id"])

    def move(hour, minute=0, second=0):
        moment = monday(hour, minute, second)
        monkeypatch.setattr(timezone, "now", lambda: moment)

    move(10)
    return move


def configure(people, *steps, limits=LIMITS):
    form = with_steps(*steps) | {"targets": limits}
    return publish(people.mona, people.it, form=form, resolvers=[person(people.omar)])


def clocks(item):
    return Target.objects.of(item)


@pytest.mark.feature("service_targets")
def test_setting_and_publishing_limits_requires_department_settings_access(desk):  # noqa: F811
    path = f"request-types/{desk.laptop.id}/"
    manager = caller(desk.mona)
    form = manager("GET", path).json()["draft"]
    change = {"draft": form | {"targets": LIMITS}}
    give(desk.omar, [DEPT_TYPES_MANAGE], {"type": desk.laptop.id})
    builder = caller(desk.omar)
    assert builder("PATCH", path, change).status_code == 403
    assert manager("PATCH", path, change).json()["draft"]["targets"] == LIMITS
    assert builder("POST", path + "publish/", {}).status_code == 403
    assert manager("POST", path + "publish/", {}).json()["unpublished_changes"] is False
    old = send(desk.sara, desk.laptop)
    assert clocks(old).count() == 2
    assert clocks(old).get(kind="response").calendar_id == org_calendar().pk

    # An editor that predates the targets keeps them while changing the form.
    form["form"]["sections"][0]["title"]["en"] = "Updated"
    assert builder("PATCH", path, {"draft": form}).json()["draft"]["targets"] == LIMITS
    assert builder("POST", path + "publish/", {}).status_code == 200
    clear = {"draft": form | {"targets": None}}
    assert builder("PATCH", path, clear).status_code == 403
    assert "targets" not in manager("PATCH", path, clear).json()["draft"]
    assert manager("POST", path + "publish/", {}).status_code == 200
    assert not clocks(send(desk.sara, desk.laptop)).exists()
    lifecycle.set_priority(desk.mona, old.pk, "high")
    assert clocks(old).get(kind="resolution").minutes == 45


@pytest.mark.feature("service_targets")
@pytest.mark.parametrize(
    "bad",
    [
        [],
        {"unknown": {"response": 1}},
        {"none": {"other": 1}},
        *({"none": {"response": n}} for n in (0, 525601, True, "1", 1.5)),
    ],
)
def test_invalid_limits_are_rejected(desk, bad):  # noqa: F811
    path = f"request-types/{desk.laptop.id}/"
    call = caller(desk.mona)
    before = call("GET", path).json()["draft"]
    assert refusal(call("PATCH", path, {"draft": before | {"targets": bad}})) == (422, "invalid_draft")
    assert call("GET", path).json()["draft"] == before


@pytest.mark.feature("service_targets")
@pytest.mark.feature("service_targets")
def test_open_starts_after_approval_and_counts_only_department_working_hours(desk, staff, at):  # noqa: F811
    approver = staff["Huda"]
    item = send(desk.sara, configure(desk, step("Check", person(approver))))
    assert not clocks(item).exists()
    at(16, 50)
    decide.decide(approver, asked(approver, item).id, "approve")
    response = clocks(item).get(kind="response")
    assert response.started_at == monday(16, 50)
    assert response.warn_at == monday(9, 6) + timedelta(days=2)
    assert response.due_at == monday(9, 10) + timedelta(days=2)
    assert clocks(item).get(kind="resolution").due_at == monday(9, 50) + timedelta(days=2)


@pytest.mark.feature("service_targets")
def test_first_public_resolver_reply_only_and_current_readers_only(desk, staff, at):  # noqa: F811
    item = send(desk.sara, configure(desk))
    at(10, 5)
    comments.add(desk.omar, item.pk, "<p>Private</p>", True)
    comments.add(desk.sara, item.pk, "<p>Any news?</p>", False)
    reader = staff["Lina"]
    grant = give(reader, "reader", {"type": item.type_id})
    comments.add(reader, item.pk, "<p>Following</p>", False)
    assert not clocks(item).filter(completed_at__isnull=False).exists()
    assert Target.objects.visible_to(reader.id).count() == 2
    take(grant)
    assert not Target.objects.visible_to(reader.id).exists()
    lend(reader, item.pk)
    assert Request.objects.visible_to(reader.id).filter(pk=item.pk).exists()
    assert not Target.objects.visible_to(reader.id).exists()

    at(10, 20)
    comments.add(desk.omar, item.pk, "<p>On it</p>", False)
    at(10, 21)
    comments.add(desk.omar, item.pk, "<p>Progress</p>", False)
    lifecycle.set_priority(desk.mona, item.pk, "high")
    response = clocks(item).get(kind="response")
    assert (response.completed_at, response.minutes, response.met) == (monday(10, 20), 20, True)
    assert clocks(item).get(kind="resolution").due_at == monday(10, 45)


@pytest.mark.feature("service_targets")
def test_waiting_priority_change_and_reopening_do_not_lose_worked_seconds(desk, at):  # noqa: F811
    item = send(desk.sara, configure(desk))
    at(10, 20, 30)
    lifecycle.transition(desk.mona, item.pk, Status.Standard.WAITING_FOR_REQUESTER)
    paused = clocks(item).get(kind="resolution")
    assert (paused.remaining_minutes, paused.due_at, paused.warn_at) == (40, None, None)
    assert clocks(item).get(kind="response").due_at == monday(10, 20)
    at(10, 50)
    lifecycle.set_priority(desk.mona, item.pk, "high")
    assert clocks(item).get(kind="resolution").remaining_minutes == 25
    at(11)
    comments.add(desk.sara, item.pk, "<p>Here it is</p>", False)
    assert clocks(item).get(kind="resolution").due_at == monday(11, 24, 30)
    at(11, 12, 30)
    lifecycle.resolve(desk.mona, item.pk)
    response = clocks(item).get(kind="response")
    assert response.completed_at == monday(11, 12, 30)
    assert response.met is False and response.breached_at == monday(10, 10)
    assert clocks(item).get(kind="resolution").met is True

    at(12)
    lifecycle.reopen(desk.sara, item.pk)
    resolution = clocks(item).get(kind="resolution")
    assert resolution.started_at == monday(10) and resolution.due_at == monday(12, 12)
    assert resolution.completed_at is None and resolution.met is None
    at(12, 13)
    lifecycle.resolve(desk.mona, item.pk)
    assert clocks(item).get(kind="resolution").met is False
    assert clocks(item).get(kind="response").completed_at == response.completed_at


def test_unconfigured_priority_has_no_result_and_cancelling_is_not_resolution(desk, at):  # noqa: F811
    item = send(desk.sara, configure(desk, limits={"high": LIMITS["high"]}))
    assert not Target.objects.visible_to(desk.sara.id).exists()
    at(10, 15)
    lifecycle.set_priority(desk.mona, item.pk, "high")
    assert clocks(item).get(kind="response").due_at == monday(10, 10)
    comments.add(desk.omar, item.pk, "<p>Reply</p>", False)
    service.cancel(desk.sara, item.pk)
    assert list(Target.objects.visible_to(desk.sara.id).values_list("kind", "met")) == [("response", False)]


@pytest.mark.feature("service_targets")
def test_resolving_while_waiting_keeps_the_original_response_and_remaining_time(desk, at):  # noqa: F811
    item = send(desk.sara, configure(desk))
    at(10, 10)
    lifecycle.transition(desk.mona, item.pk, Status.Standard.WAITING_FOR_REQUESTER)
    at(12)
    lifecycle.resolve(desk.mona, item.pk)
    assert clocks(item).get(kind="response").met is False
    assert clocks(item).get(kind="resolution").met is True
    at(13)
    lifecycle.reopen(desk.sara, item.pk)
    assert clocks(item).get(kind="resolution").due_at == monday(13, 50)
    at(14)
    lifecycle.transition(desk.mona, item.pk, Status.Standard.WAITING_FOR_REQUESTER)
    at(15)
    comments.add(desk.sara, item.pk, "<p>Fixed</p>", False)
    at(15, 2)
    lifecycle.resolve(desk.mona, item.pk)
    missed = clocks(item).get(kind="resolution")
    assert missed.met is False and missed.breached_at == monday(13, 50)
    assert clocks(item).get(kind="response").completed_at == monday(12)


def told():
    """Whom the clock told of what since the last look."""
    rows = Notification.objects.filter(data__pz__kind__startswith="request.target_")
    found = sorted((row.receiver.display_name, row.data["pz"]["kind"].removeprefix("request.target_")) for row in rows)
    rows.delete()
    return found


@pytest.mark.feature("notifications")
def test_once_when_little_time_is_left_and_once_when_none_is(desk, at):  # noqa: F811
    item = send(desk.sara, configure(desk, limits={"none": {"resolution": 60}}))
    check_step_targets()
    assert told() == []
    at(10, 48)
    check_step_targets()
    assert told() == [("Mona", "near")], "nobody has it, so its manager"
    lifecycle.take(desk.omar, item.pk)
    # A pause moves both times and starts nothing again.
    lifecycle.transition(desk.omar, item.pk, "waiting_for_requester")
    at(12)
    check_step_targets()
    lifecycle.transition(desk.omar, item.pk, "in_progress")
    at(12, 11)
    check_step_targets()
    assert told() == []
    at(12, 13)
    for _ in range(2):
        check_step_targets()
    assert told() == [("Mona", "missed"), ("Omar", "missed")]
    lifecycle.transition(desk.omar, item.pk, "waiting_for_requester")
    at(14)
    lifecycle.transition(desk.omar, item.pk, "in_progress")
    at(16)
    check_step_targets()
    assert told() == []


@pytest.mark.feature("notifications")
def test_a_pause_does_not_hide_that_the_time_had_passed(desk, at):  # noqa: F811
    item = send(desk.sara, configure(desk, limits={"none": {"resolution": 60}}))
    lifecycle.take(desk.omar, item.pk)
    at(11, 5)
    lifecycle.transition(desk.omar, item.pk, "waiting_for_requester")
    assert told() == [("Mona", "missed"), ("Omar", "missed")]
    at(12)
    check_step_targets()
    assert told() == []


@pytest.mark.feature("notifications")
def test_nobody_is_told_once_it_is_done(desk, at):  # noqa: F811
    item = send(desk.sara, configure(desk))
    lifecycle.take(desk.omar, item.pk)
    comments.add(desk.omar, item.pk, "<p>On it</p>", False)
    lifecycle.resolve(desk.omar, item.pk)
    at(16)
    check_step_targets()
    assert told() == []


@pytest.mark.feature("notifications")
def test_the_upgrade_does_not_tell_of_everything_that_was_ever_late(desk, at):  # noqa: F811
    """Before it nobody looked at running clocks, so all of them would be news at once."""
    limits = {"none": {"response": 20, "resolution": 60}}
    late, near = (send(desk.sara, configure(desk, limits=limits)) for _ in range(2))
    Target.objects.of(near).filter(kind="response").delete()
    Target.objects.of(near).update(due_at=monday(14))
    at(12)
    then = MigrationLoader(connection).project_state(("pz_req", "0013_targets_missed_before")).apps
    import_module("projectzero.req.migrations.0013_targets_missed_before").missed(then, None)
    check_step_targets()
    assert told() == []
    assert all(clock.breached_at == clock.due_at for clock in clocks(late))
    at(14, 1)
    check_step_targets()
    assert told() == [("Mona", "missed")]
