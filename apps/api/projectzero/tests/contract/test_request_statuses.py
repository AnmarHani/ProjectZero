# SPDX-License-Identifier: AGPL-3.0-only

"""A department renames, adds, orders and deletes the statuses of its work on requests."""

import pytest

from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, departments
from projectzero.req.models import Status, Target
from projectzero.req.service import lifecycle
from projectzero.tests.desk import (  # noqa: F401
    QUESTIONS,
    again,
    both,
    caller,
    desk,
    draft,
    person,
    publish,
    refusal,
    send,
    staff,
)
from plane.db.models import Issue, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("statuses")]


@pytest.fixture
def address(desk):  # noqa: F811
    return f"departments/{desk.it.id}/request-statuses/"


def lines(call, address):
    rows = call("GET", address).json()["results"]
    return [
        {"id": row["id"], "standard": row["standard"], "name": both(row["name"]["en"], row["name"]["ar"])}
        for row in rows
    ]


def new(standard, en):
    return {"id": None, "standard": standard, "name": both(en)}


@pytest.fixture
def ordered(desk, address):  # noqa: F811
    """The department has a second name for "In progress", right after it."""
    call = caller(desk.mona)
    rows = lines(call, address)
    answer = call("PUT", address, {"statuses": [*rows[:2], new("in_progress", "Ordered"), *rows[2:]]})
    assert answer.status_code == 200, answer.content
    return Status.objects.get(name_en="Ordered")


def test_rename_add_and_order(desk, address, ordered):  # noqa: F811
    call = caller(desk.mona)
    rows = lines(call, address)
    assert [row["name"]["en"] for row in rows] == [
        "Open",
        "In progress",
        "Ordered",
        "Waiting for requester",
        "Resolved",
    ]
    assert (ordered.state.group, ordered.state.name, ordered.is_system) == ("started", "Ordered", False)
    rows[0]["name"]["en"], rows[1]["name"]["en"] = "In progress", "Open"
    rows[2], rows[3] = rows[3], rows[2]
    assert call("PUT", address, {"statuses": rows}).status_code == 200
    assert lines(call, address) == rows
    names = Status.objects.filter(department=desk.it).order_by("position").values_list("name_en", "state__name")
    assert [en for en, _ in names][-3:] == ["Closed", "Rejected", "Cancelled"]
    assert all(en == state for en, state in names)
    assert AuditEntry.objects.filter(action="department.request_statuses").count() == 2
    # The same list again changes nothing.
    call("PUT", address, {"statuses": rows})
    assert AuditEntry.objects.filter(action="department.request_statuses").count() == 2


def test_a_request_gets_one_and_the_rules_see_the_standard_one(desk, ordered):  # noqa: F811
    form = draft(*QUESTIONS) | {"targets": {"none": {"resolution": 60}}}
    request = send(desk.sara, publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)]))
    lifecycle.take(desk.omar, request.pk)
    omar, path = caller(desk.omar), f"requests/{request.pk}/"
    offered = omar("GET", path).json()["pz"]["statuses"]
    assert [one["label"] for one in offered][:3] == ["Open", "In progress", "Ordered"]
    clock = Target.objects.of(request).get()
    row = omar("POST", path + "status/", {"status": "in_progress", "id": str(ordered.id)})
    assert row.status_code == 200, row.content
    assert row.json()["pz"]["status"]["standard"] == "in_progress"
    assert (row.json()["pz"]["status"]["label"], row.json()["state_id"]) == ("Ordered", str(ordered.state_id))
    assert Target.objects.of(request).get().running_since == clock.running_since
    seen = caller(desk.sara)("GET", path + "activity/").json()["results"]
    assert seen[-1]["kind"] == "status" and seen[-1]["status"]["label"] == "Ordered"
    # From there it goes on like from any other.
    assert omar("POST", path + "resolve/").json()["pz"]["status"]["standard"] == "resolved"


def test_a_deleted_one_gives_its_requests_back(desk, address, ordered):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    lifecycle.take(desk.omar, request.pk)
    lifecycle.transition(desk.omar, request.pk, "in_progress", ordered.id)
    call = caller(desk.mona)
    rows = [row for row in lines(call, address) if row["id"] != str(ordered.id)]
    more = call("PUT", address, {"statuses": [*rows, new("in_progress", "At the shop")]}).json()["results"]
    # It left the list without a word, so the standard one took over.
    assert again(request).status.name_en == "In progress"
    assert not Status.objects.filter(id=ordered.id).exists()
    assert not State.objects.filter(id=ordered.state_id).exists()

    shop = next(row["id"] for row in more if row["name"]["en"] == "At the shop")
    lifecycle.transition(desk.omar, request.pk, "in_progress", shop)
    rows = [row for row in lines(call, address) if row["id"] != shop]
    kept = call("PUT", address, {"statuses": [*rows, new("in_progress", "Packed"), new("open", "New")]}).json()[
        "results"
    ]
    ids = {row["name"]["en"]: row["id"] for row in kept}
    lifecycle.transition(desk.omar, request.pk, "in_progress", ids["Packed"])
    rows = [row for row in lines(call, address) if row["id"] != ids["Packed"]]
    # "New" means something else, and nobody took the request away from Omar.
    assert call("PUT", address, {"statuses": rows, "move": {ids["Packed"]: ids["New"]}}).status_code == 200
    now = again(request)
    assert (now.status.name_en, Issue.all_objects.get(pk=request.pk).state_id) == ("In progress", now.status.state_id)


def test_what_is_refused(desk, address, ordered):  # noqa: F811
    call = caller(desk.mona)
    rows = lines(call, address)

    def put(rows):
        return refusal(call("PUT", address, {"statuses": rows}))

    assert put(rows[1:]) == (409, "standard_status")
    assert put([*rows, new("open", " ordered ")]) == (422, "name_twice")
    assert put([*rows, new("open", "Closed")]) == (422, "name_twice")
    assert put([*rows, new("open", "")]) == (422, "no_name")
    assert put([*rows, {**new("open", "x"), "id": "11111111-1111-4111-8111-111111111111"}]) == (409, "statuses_changed")
    assert put([*rows, new("closed", "Archive")])[0] in (400, 422)
    assert lines(call, address) == rows


@pytest.mark.feature("security")
def test_only_whoever_runs_the_department(desk, address, staff, ordered):  # noqa: F811
    before = lines(caller(desk.mona), address)
    for user in (desk.omar, desk.sara, staff["Adam"]):
        assert caller(user)("GET", address).status_code in (403, 404)
        assert caller(user)("PUT", address, {"statuses": before[:4]}).status_code in (403, 404)
    assert lines(caller(desk.mona), address) == before


@pytest.mark.feature("security")
def test_not_one_of_another_department(desk, workspace, ordered):  # noqa: F811
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="HR")
    other = Status.objects.get(department=hr, standard="in_progress")
    request = send(desk.sara, desk.laptop)
    lifecycle.take(desk.omar, request.pk)
    answer = caller(desk.omar)("POST", f"requests/{request.pk}/status/", {"status": "in_progress", "id": str(other.id)})
    assert refusal(answer) == (409, "status_gone")
