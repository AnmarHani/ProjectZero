# SPDX-License-Identifier: AGPL-3.0-only

"""How many requests wait, and for how long: numbers for org admins, and the departments of whoever reads requests."""

from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.org import changes, departments
from projectzero.req import service, types
from projectzero.req.models import Step
from projectzero.req.service import lifecycle
from projectzero.tests.desk import (  # noqa: F401
    ICON,
    as_if,
    ask_approval,
    both,
    caller,
    desk,
    person,
    publish,
    send,
    staff,
    step,
    write,
)
from projectzero.tests.give import ORG, give, lend

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("overview")]


def days_ago(days):
    return timezone.now() - timedelta(days=days)


@pytest.fixture
def some(desk, staff):  # noqa: F811
    """One waits for approval, two are open and one of them is old, one is in progress, one resolved, one a draft."""
    waiting = ask_approval(desk, step("budget", person(staff["Huda"])))
    old = as_if(
        send(desk.sara, desk.laptop, title="Secret of the director"), opened_at=days_ago(9), submitted_at=days_ago(9)
    )
    send(desk.sara, desk.laptop)
    taken, done = send(desk.sara, desk.laptop), send(desk.sara, desk.laptop)
    lifecycle.take(desk.omar, taken.pk)
    lifecycle.take(desk.omar, done.pk)
    lifecycle.resolve(desk.omar, done.pk)
    write(desk.sara, desk.laptop)
    service.cancel(desk.sara, send(desk.sara, desk.laptop).pk)
    return {"waiting": waiting, "old": old}


def mine(user):
    return caller(user)("GET", "me/requests-overview/").json()["results"]


def test_an_org_admin_gets_numbers_of_every_type_and_no_more(desk, some, make_user):  # noqa: F811
    admin = make_user("ada@example.com", display_name="Ada")
    give(admin, "admin", ORG)
    with changes.change(desk.mona) as ch:
        types.create(ch, desk.it, both("Not published yet"), ICON)
    answer = caller(admin)("GET", "overview/")
    rows = answer.json()["requests"]
    numbers = {key: sorted(row[key] for row in rows) for key in ("waiting", "open", "in_progress", "resolved", "older")}
    assert numbers == {"waiting": [0, 1], "open": [0, 2], "in_progress": [0, 1], "resolved": [0, 1], "older": [0, 1]}
    assert {row["department"] for row in rows} == {"IT"}
    text = answer.content.decode()
    for secret in ("Secret of the director", "Sara", "Omar", "IT-", str(some["old"].pk), "Not published yet"):
        assert secret not in text
    assert mine(admin) == []


@pytest.mark.feature("access")
def test_a_manager_sees_the_whole_department(desk, some):  # noqa: F811
    [row] = mine(desk.mona)
    longest = row.pop("longest")
    assert {key: row[key] for key in row if key != "id"} == {
        "code": "IT",
        "label": "IT",
        "waiting": 1,
        "open": 2,
        "in_progress": 1,
        "resolved": 1,
        "older": 1,
        "late": 0,
    }
    assert longest["number"] == f"IT-{some['old'].issue.sequence_id}"
    Step.objects.of(some["waiting"]).update(escalate_at=days_ago(1), activated_at=days_ago(20))
    [row] = mine(desk.mona)
    assert (row["late"], row["longest"]["number"]) == (1, f"IT-{some['waiting'].issue.sequence_id}")


@pytest.mark.feature("access")
def test_others_count_only_what_they_read_there(desk, some, staff, workspace):  # noqa: F811
    """A resolver counts nothing before it is open. Who asks, approves or reads one in an emergency counts nothing."""
    [row] = mine(desk.omar)
    assert (row["waiting"], row["open"], row["in_progress"]) == (0, 2, 1)
    adam = staff["Adam"]
    lend(adam, some["old"].pk)
    for user in (desk.sara, staff["Huda"], adam):
        assert mine(user) == []
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="HR")
    give(adam, "manager", {"department": hr.id})
    assert mine(adam) == [], "nothing was sent there, and the other department is not named"
    send(desk.sara, publish(adam, hr, resolvers=[person(adam)]))
    assert [row["code"] for row in mine(adam)] == ["HR"]
