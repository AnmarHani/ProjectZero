# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import UTC, datetime, timedelta
from time import perf_counter
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from projectzero.core.calendar_models import Calendar
from projectzero.org import changes, departments
from projectzero.req import department_requests
from projectzero.req.models import Request, Status, Step, Target
from projectzero.req.service import comments, lifecycle
from projectzero.tests.desk import (  # noqa: F401
    both,
    caller,
    desk,
    person,
    publish,
    send,
    set_people,
    staff,
    step,
    with_steps,
    write,
)
from projectzero.tests.give import ORG, give
from plane.db.models import Issue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("queue")]


def page(user, department, query=""):
    response = caller(user)("GET", f"departments/{department.id}/requests/{query}")
    assert response.status_code == 200, response.content
    return response.json()


def shown(user, request):
    return caller(user)("GET", f"requests/{request.pk}/").json()


def test_counts_and_rows_for_each_role(desk, staff):  # noqa: F811
    approver, reader, admin = (staff[name] for name in ("Huda", "Adam", "Lina"))
    give(admin, "admin", ORG)
    purchase = publish(
        desk.mona,
        desk.it,
        name=both("Purchase"),
        form=with_steps(step("Budget", person(approver))),
        resolvers=[person(desk.omar)],
        viewers=[person(reader)],
    )
    write(desk.sara, purchase)
    laptop = send(desk.sara, desk.laptop)
    waiting = send(desk.sara, purchase)
    for user, visible in [
        (desk.mona, [laptop, waiting]),
        (desk.omar, [laptop]),
        (reader, [waiting]),
        (approver, []),
        (desk.sara, []),
        (admin, []),
    ]:
        data = page(user, desk.it)
        assert data["counts"] == {
            "all": len(visible),
            "waiting_for_approval": int(waiting in visible),
            "open": int(laptop in visible),
            "in_progress": 0,
            "resolved": 0,
            "late": 0,
        }
        assert [row["id"] for row in data["results"]] == [str(item.pk) for item in visible]
        assert data["next_cursor"] is None
    assert page(reader, desk.it, f"?type={desk.laptop.id}")["counts"]["all"] == 0
    columns = Status.objects.filter(department=desk.it).exclude(standard=Status.Standard.DRAFT).order_by("position")
    assert [one["id"] for one in page(reader, desk.it)["statuses"]] == [str(one.id) for one in columns]
    assert page(desk.mona, desk.it, f"?team={uuid4()}")["results"] == []


def test_an_unknown_department_and_a_hidden_one_look_the_same(desk, staff):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        other = departments.create(ch, code="OPS", name_en="Operations")
    give(staff["Lina"], "admin", ORG)
    call = caller(staff["Lina"])
    refused = call("GET", f"departments/{other.id}/requests/")
    assert refused.status_code == 404
    assert refused.content == call("GET", f"departments/{uuid4()}/requests/").content


@pytest.mark.feature("queue")
def test_both_lists_share_the_row_and_only_offer_permitted_actions(desk, staff):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        set_people(ch, desk.laptop, viewers=[person(staff["Adam"])])
    laptop = send(desk.sara, desk.laptop)
    for status, allowed in (("open", ["take"]), ("in_progress", ["status"])):
        [row] = page(desk.omar, desk.it)["results"]
        [mine] = caller(desk.omar)("GET", "me/to-resolve/").json()["results"]
        assert row == {key: mine[key] for key in row}
        assert (row["status"]["standard"], row["type"]["category"], row["can"]) == (status, "request", allowed)
        assert row["step"] is row["team"] is row["target"] is row["due_at"] is None
        assert row["ref"].startswith("IT-") and row["submitted_at"]
        assert page(staff["Adam"], desk.it)["results"][0]["can"] == []
        assert {"assign", "status"} <= set(page(desk.mona, desk.it)["results"][0]["can"])
        # A card moves on the board when the request's own status menu offers the same.
        for user in (desk.omar, staff["Adam"], desk.mona):
            [shown] = page(user, desk.it)["results"]
            offered = caller(user)("GET", f"requests/{laptop.pk}/").json()["pz"]["statuses"]
            assert ("status" in shown["can"]) == bool(offered)
        if status == "open":
            lifecycle.take(desk.omar, laptop.pk)
        else:
            assert row["assignees"] == [{"id": str(desk.omar.id), "display_name": "Omar"}]


def test_late_steps_first_filter_counts_paging_and_calendar(desk, staff):  # noqa: F811
    old = send(desk.sara, desk.laptop)
    calendar = Calendar.objects.create(name_en="Office", week=[[["00:00", "23:59"]]] * 7)
    with changes.automatic():
        desk.it.calendar_id = calendar.id
        desk.it.save()
    first = step("Budget", person(staff["Huda"])) | {"target": {"minutes": 480}}
    purchase = publish(
        desk.mona, desk.it, form=with_steps(first, step("IT", person(desk.mona))), resolvers=[person(desk.omar)]
    )
    waiting = send(desk.sara, purchase)
    Step.objects.of(waiting).filter(number=1).update(escalate_at=timezone.now() - timedelta(minutes=25))
    front = page(desk.mona, desk.it, "?per_page=1")
    assert front["counts"]["late"] == 1
    [row] = front["results"]
    assert row["id"] == str(waiting.pk)
    step_info = row["step"]
    assert step_info["since"] and step_info["late_minutes"] in (24, 25)
    assert (step_info["number"], step_info["of"], step_info["name"], step_info["waiting_for"]) == (
        1,
        2,
        "Budget",
        ["Huda"],
    )
    rest = page(desk.mona, desk.it, "?per_page=1&cursor=" + front["next_cursor"])
    assert rest["results"][0]["id"] == str(old.pk) and rest["next_cursor"] is None
    filtered = page(desk.mona, desk.it, "?filter=late")
    assert filtered["counts"] == front["counts"] and filtered["results"] == [row]
    assert page(desk.omar, desk.it)["counts"]["late"] == 0


def test_service_deadlines_are_late_only_for_readers_of_the_request(desk, staff, monkeypatch):  # noqa: F811
    at = datetime(2026, 12, 21, 10, tzinfo=UTC)
    monkeypatch.setattr(timezone, "now", lambda: at)
    calendar = Calendar.objects.create(name_en="Office", week=[[["09:00", "17:00"]]] * 5 + [[], []])
    reader = staff["Adam"]
    with changes.change(desk.mona, "test") as ch:
        desk.it.calendar_id = calendar.id
        desk.it.save(update_fields=["calendar_id"])
        set_people(ch, desk.laptop, viewers=[person(reader)])
    old = send(desk.sara, desk.laptop)
    timed = publish(
        desk.mona,
        desk.it,
        form=with_steps() | {"targets": {"none": {"response": 20, "resolution": 60}}},
        resolvers=[person(desk.omar)],
    )
    waiting = send(desk.sara, timed)
    at += timedelta(minutes=20)
    due = page(desk.mona, desk.it, f"?type={timed.id}")
    assert due["counts"]["late"] == 0
    assert due["results"][0]["target"] == {"kind": "respond", "state": "at_risk", "minutes": 0}
    assert due["results"][0]["due_at"].startswith("2026-12-21T10:20")
    at += timedelta(minutes=10)

    result = page(desk.mona, desk.it)
    first, second = result["results"]
    assert result["counts"]["late"] == 1
    assert first["id"] == str(waiting.pk) and second["id"] == str(old.pk)
    assert first["target"] == {"kind": "respond", "state": "late", "minutes": 10}
    assert first["step"] is None
    assert page(desk.mona, desk.it, "?filter=late")["results"] == [first]
    resolve = caller(desk.omar)("GET", "me/to-resolve/").json()["results"]
    matching = next(row for row in resolve if row["id"] == str(waiting.pk))
    assert matching["target"] == matching["pz"]["target"] == first["target"]
    # Its page shows the same, also to whoever asked for it.
    for user in (desk.omar, desk.sara):
        assert shown(user, waiting)["pz"]["target"] == first["target"]
    assert shown(desk.mona, old)["pz"]["target"] is None
    assert page(reader, desk.it, "?filter=late")["results"] == []
    assert page(reader, desk.it)["counts"]["late"] == 0

    comments.add(desk.omar, waiting.pk, "<p>On it</p>", False)
    assert page(desk.mona, desk.it)["counts"]["late"] == 0
    assert page(desk.mona, desk.it, f"?type={timed.id}")["results"][0]["target"] == {
        "kind": "resolve",
        "state": "scheduled",
        "minutes": 30,
    }
    lifecycle.transition(desk.mona, waiting.pk, Status.Standard.WAITING_FOR_REQUESTER)
    at += timedelta(minutes=45)
    paused = page(desk.mona, desk.it, f"?type={timed.id}")
    assert paused["counts"]["late"] == 0
    assert paused["results"][0]["target"] == {"kind": "resolve", "state": "paused", "minutes": 30}
    assert shown(desk.mona, waiting)["pz"]["target"] == paused["results"][0]["target"]
    comments.add(desk.sara, waiting.pk, "<p>Here you go</p>", False)
    at += timedelta(minutes=45)
    [late] = page(desk.mona, desk.it, "?filter=late")["results"]
    assert late["target"] == {"kind": "resolve", "state": "late", "minutes": 15}


@pytest.mark.slow
def test_page_queries_on_two_thousand_requests(desk, monkeypatch):  # noqa: F811
    at = datetime(2026, 12, 21, 10, tzinfo=UTC)
    monkeypatch.setattr(timezone, "now", lambda: at)
    sample = send(desk.sara, desk.laptop)
    source = sample.issue
    items = Issue.objects.bulk_create(
        Issue(
            name=f"Laptop {n}",
            sequence_id=n,
            workspace_id=source.workspace_id,
            project_id=source.project_id,
            state_id=source.state_id,
            type_id=source.type_id,
        )
        for n in range(2, 2001)
    )
    Request.objects.system("test").bulk_create(
        Request(
            issue=item,
            type=desk.laptop,
            department=desk.it,
            type_version_id=sample.type_version_id,
            status_id=sample.status_id,
            requester=desk.sara,
            submitted_by=desk.sara,
            submitted_at=sample.submitted_at,
            opened_at=sample.opened_at,
        )
        for item in items
    )
    calendar = Calendar.objects.create(name_en="Office", week=[[["09:00", "17:00"]]] * 5 + [[], []])
    Target.objects.system("test").bulk_create(
        Target(
            request_id=item.pk,
            kind=Target.Kind.RESPONSE,
            minutes=30,
            calendar_id=calendar.id,
            started_at=at,
            running_since=at,
            due_at=at + timedelta(minutes=30),
        )
        for item in [source, *items]
    )
    measure = department_requests.page
    timings = []

    def measured(*args, **kwargs):
        start = perf_counter()
        with CaptureQueriesContext(connection) as queries:
            result = measure(*args, **kwargs)
        timings.append((len(queries), round((perf_counter() - start) * 1000, 1)))
        assert len(queries) <= 3
        return result

    monkeypatch.setattr(department_requests, "page", measured)
    for cursor in (0, 1000, 1950):
        data = page(desk.mona, desk.it, f"?cursor={cursor}")
        assert data["counts"]["open"] == 2000 and len(data["results"]) == 50
        assert all(row["target"] == {"kind": "respond", "state": "scheduled", "minutes": 30} for row in data["results"])
    print("Department requests, 2,000 rows, page of 50 (SQL queries, ms)", timings)
