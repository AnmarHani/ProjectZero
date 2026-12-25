# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.db.models import F, Sum
from django.utils import timezone

from projectzero.proj.budget_models import Budget, Expense, Rate
from projectzero.proj.budgets import visible_budgets
from projectzero.proj.time_models import TimeEntry
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give, lend, take
from projectzero.tests.office import make_project
from plane.db.models import Issue, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("budgets")]


@pytest.fixture
def web(workspace, make_user):
    project = make_project(workspace, "Website", "WEB")
    item = Issue.objects.create(project=project, name="Design")
    place = {"project": project.id}
    manager, member = (make_user(f"{name}@office.example", display_name=name) for name in ("Mona", "Sara"))
    give(manager, "manager", place)
    give(member, "editor", place)
    url = f"projects/{project.id}/budget/"
    call = caller(manager)
    first = call("GET", url)
    assert first.status_code == 200 and first.json()["amount"] is None
    assert first.json()["remaining"] is None and first.json()["can_manage"]
    today = date.fromisoformat(first.json()["today"])
    return SimpleNamespace(
        project=project, item=item, manager=manager, member=member, url=url, call=call, today=today, place=place
    )


def money(amount, currency="SAR"):
    return {"amount": amount, "currency": currency}


def expense(web, amount="25.40", **more):
    return money(amount) | {"spent_on": web.today.isoformat(), "note": "Hosting"} | more


def rate(web, amount="90", **more):
    return money(amount) | {"starts_on": web.today.isoformat(), "user_id": str(web.member.id)} | more


def set_budget(web, currency="SAR"):
    answer = web.call("PUT", web.url, money("500", currency))
    assert answer.status_code == 200, answer.content
    return answer.json()


@pytest.mark.feature("dashboards")
def test_pricing_uses_the_latest_effective_rate_per_person_and_project_once(web):
    set_budget(web)
    old = web.today - timedelta(days=7)
    for day, price in ((old, 60), (web.today, 90), (web.today + timedelta(days=1), 150)):
        Rate.objects.create(project=web.project, user=web.member, starts_on=day, **money(price))
    for amount in ("1.25", "2.50"):
        Expense.objects.create(project=web.project, spent_on=web.today, **money(amount))

    def log(day, **extra):
        return TimeEntry.objects.create(
            **{"issue": web.item, "user": web.member, "entry_date": day, "minutes": 30, **extra}
        )

    now = timezone.now()
    log(old - timedelta(days=1))  # no rate yet
    log(old)
    log(web.today, started_at=now - timedelta(minutes=30), ended_at=now)
    log(web.today, user=web.manager)  # no rate for this person
    log(web.today, started_at=now, paused_at=now)  # unfinished
    log(web.today, issue=Issue.objects.create(project=web.project, name="Draft", is_draft=True))
    gone = Issue.objects.create(project=web.project, name="Deleted")
    log(web.today, issue=gone)
    Issue.objects.filter(pk=gone.id).update(deleted_at=now)
    answer = web.call("GET", web.url).json()
    assert answer["expense_total"] == "3.75" and answer["labor_total"] == "75.00"
    assert answer["unpriced_entries"] == 2
    assert answer["spent"] == "78.75" and answer["remaining"] == "421.25"
    summary = (
        visible_budgets(web.manager.id).values("project_id").annotate(total=Sum(F("expense_total") + F("labor_total")))
    )
    assert list(summary) == [{"project_id": web.project.id, "total": Decimal("78.75")}]


@pytest.mark.parametrize(
    ("currency", "price", "expected"),
    [("JPY", "10", "1"), ("SAR", "1", "0.05"), ("KWD", "1.001", "0.050")],
)
def test_round_once_per_project_to_its_currency(web, currency, price, expected):
    set_budget(web, currency)
    Rate.objects.create(project=web.project, user=web.member, starts_on=web.today, **money(price, currency))
    for _ in range(3):
        TimeEntry.objects.create(issue=web.item, user=web.member, entry_date=web.today, minutes=1)
    assert web.call("GET", web.url).json()["labor_total"] == expected


@pytest.mark.feature("budgets")
def test_invisible_without_both_permissions_and_after_revocation(web, make_user, client):
    set_budget(web)
    assert client.get("/api/pz/" + web.url).status_code == 401
    no_read, emergency = (make_user(f"{who}@example.com") for who in ("no-read", "emergency"))
    give(no_read, ["project.money.read", "project.money.manage"], web.place)
    lend(emergency, web.item.id)
    for user in (web.member, no_read, emergency):
        assert not visible_budgets(user.id).exists()
        for method, suffix in (("GET", ""), ("PUT", ""), ("POST", "expenses/"), ("POST", "rates/")):
            assert refusal(caller(user)(method, web.url + suffix, {})) == (404, "not_found")
    grant = give(web.member, ["project.money.read"], web.place)
    assert visible_budgets(web.member.id).get().project_id == web.project.id
    take(grant)
    assert not visible_budgets(web.member.id).exists()
    assert caller(web.member)("GET", web.url).status_code == 404
    Project.objects.filter(id=web.project.id).update(archived_at=timezone.now())
    assert not visible_budgets(web.manager.id).exists()
    assert web.call("PUT", web.url, money("20")).status_code == 404


@pytest.mark.feature("budgets")
def test_money_reader_sees_no_rates_or_expenses_from_another_project(web, workspace):
    set_budget(web)
    second = make_project(workspace, "Private", "PRV")
    for person in (web.manager, web.member):
        give(person, "reader", {"project": second.id})
    give(web.member, ["project.money.read"], web.place)
    Budget.objects.create(project=second, **money(1000))
    cost = Expense.objects.create(project=second, spent_on=web.today, note="Private expense", **money(187))
    hourly = Rate.objects.create(project=second, user=web.member, starts_on=web.today, **money(789))
    TimeEntry.objects.create(issue=web.item, user=web.member, entry_date=web.today, minutes=60)
    reader = caller(web.member)
    assert reader("GET", f"projects/{second.id}/budget/").status_code == 404
    answer = reader("GET", web.url).json()
    assert answer["rates"] == answer["expenses"] == answer["people"] == []
    assert answer["spent"] == "0.00" and answer["unpriced_entries"] == 1 and not answer["can_manage"]
    assert list(visible_budgets(web.member.id).values_list("project_id", flat=True)) == [web.project.id]
    assert reader("PUT", web.url, money("100")).status_code == 403
    for suffix, row, data in (("expenses", cost, expense(web)), ("rates", hourly, rate(web))):
        url = web.url + suffix + "/"
        assert reader("POST", url, data).status_code == 403
        assert reader("PUT", url + str(row.pk) + "/", data).status_code == 403
        assert web.call("PUT", url + str(row.pk) + "/", data).status_code == 404
    assert Rate.objects.get(pk=hourly.pk).amount == 789 and Expense.objects.get(pk=cost.pk).amount == 187


def test_expenses_cannot_be_added_in_the_future_or_relabelled(web):
    url = web.url + "expenses/"
    assert refusal(web.call("POST", url, expense(web))) == (409, "budget_required")
    set_budget(web)
    tomorrow = (web.today + timedelta(days=1)).isoformat()
    assert refusal(web.call("POST", url, expense(web, spent_on=tomorrow))) == (422, "future_expense")
    for bad in ("0", "-2", "1.234", "1e2", "NaN", "123456789012345", True):
        assert web.call("POST", url, expense(web, bad)).status_code == 422
    assert refusal(web.call("POST", url, expense(web, currency="USD"))) == (409, "currency_mismatch")
    first = web.call("POST", url, expense(web))
    assert first.status_code == 201 and first.json()["expense_total"] == "25.40"
    row = url + first.json()["expenses"][0]["id"] + "/"
    assert web.call("PUT", row, expense(web, spent_on=tomorrow)).status_code == 422
    changed = web.call("PUT", row, expense(web, "600.80", note="Travel")).json()
    assert changed["remaining"] == "-100.80" and changed["expenses"][0]["note"] == "Travel"
    assert refusal(web.call("PUT", web.url, money("3", "USD"))) == (409, "currency_locked")
    assert web.call("PUT", web.url, money("800")).json()["remaining"] == "199.20"


def test_an_unpriced_period_can_be_covered_but_a_rate_cannot_reprice_work(web, make_user):
    url = web.url + "rates/"
    set_budget(web)
    other = make_user("outsider@example.com")
    assert refusal(web.call("POST", url, rate(web, user_id=str(other.id)))) == (422, "unknown_member")
    assert refusal(web.call("POST", url, rate(web, currency="USD"))) == (409, "currency_mismatch")
    TimeEntry.objects.create(issue=web.item, user=web.member, entry_date=web.today, minutes=60)
    old = rate(web, starts_on=(web.today - timedelta(days=7)).isoformat())
    first = web.call("POST", url, old)
    assert first.status_code == 201 and first.json()["labor_total"] == "90.00"
    row = url + first.json()["rates"][0]["id"] + "/"
    assert refusal(web.call("PUT", row, old | {"amount": "10"})) == (409, "rate_history")
    assert refusal(web.call("POST", url, rate(web, "120"))) == (409, "rate_history")
    assert refusal(web.call("PUT", web.url, money("3", "USD"))) == (409, "currency_locked")
    future = rate(web, "100", starts_on=(web.today + timedelta(days=1)).isoformat())
    added = web.call("POST", url, future).json()
    assert len(added["rates"]) == 2 and added["labor_total"] == "90.00"
    assert refusal(web.call("POST", url, future)) == (409, "rate_history")
    changed = web.call("PUT", url + added["rates"][0]["id"] + "/", future | {"amount": "110"}).json()
    assert changed["rates"][0]["amount"] == "110.00" and changed["labor_total"] == "90.00"


def test_mixed_currency_rows_never_produce_partial_totals(web):
    set_budget(web)
    Expense.objects.create(project=web.project, spent_on=web.today, **money(5, "JPY"))
    assert not visible_budgets(web.manager.id).exists()
    assert refusal(web.call("GET", web.url)) == (409, "currency_mismatch")
