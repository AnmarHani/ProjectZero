# SPDX-License-Identifier: AGPL-3.0-only

"""Unit checks for formula rounding, result types, timezone dates and loop graphs."""

from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from projectzero.items import formulas
from projectzero.items.field_models import Field
from projectzero.items.formula import Env, FieldInput, FieldTable, check, evaluate, kinds, loop_through
from projectzero.items.formula.values import as_text

pytestmark = [pytest.mark.unit, pytest.mark.feature("formulas")]


@pytest.mark.parametrize(
    ("currency", "price", "factor", "expected"),
    [
        ("KWD", "0.105", "1.15", Decimal("0.121")),
        ("USD", "10.005", "1.15", Decimal("11.51")),
        ("USD", "0.005", "1", Decimal("0.01")),
        ("USD", "0.025", "1", Decimal("0.03")),
        ("KWD", "0.0005", "1", Decimal("0.001")),
        ("JPY", "10.5", "1", Decimal("11")),
    ],
)
def test_money_rounds_once_half_up(currency, price, factor, expected):
    table = FieldTable([FieldInput("p", "Price", kinds.money(currency))])
    checked = check(f"{{Price}} * {factor}", table)
    assert checked.ok, checked.problems
    result = evaluate(checked.tree, checked.type, Env(today=date(2027, 1, 1), fields={"p": Decimal(price)}))
    assert (result.value, result.error) == (expected, "")


@pytest.mark.parametrize(
    ("currency", "amount", "expected"),
    [
        ("USD", "0.005", "0.01 USD"),
        ("USD", "0.025", "0.03 USD"),
        ("KWD", "0.0005", "0.001 KWD"),
    ],
)
def test_money_text_rounds_half_up(currency, amount, expected):
    assert as_text(Decimal(amount), kinds.money(currency), UTC) == expected


def test_mixed_currency_is_refused():
    table = FieldTable(
        [
            FieldInput("a", "SAR price", kinds.money("SAR")),
            FieldInput("b", "USD price", kinds.money("USD")),
        ]
    )
    checked = check("{SAR price} + {USD price}", table)
    assert not checked.ok
    assert [problem.code for problem in checked.problems] == ["mixed_currencies"]


def test_three_field_loop_detected():
    graph = {"a": {"b"}, "b": {"c"}, "c": {"a"}}
    assert loop_through(graph, "a") == ["a", "b", "c"]
    assert loop_through({"a": {"b"}, "b": {"c"}, "c": set()}, "a") is None


def test_result_type_of_returns_stored_column_kind():
    money_field = Field(type="formula", config={"source": "1", "result_type": "money:SAR"})
    date_field = Field(type="formula", config={"source": "TODAY()", "result_type": "date"})
    text_field = Field(type="formula", config={"source": '"hi"', "result_type": "text"})
    empty_field = Field(type="formula", config={})
    assert formulas.result_type_of(money_field) == "money"
    assert formulas.result_type_of(date_field) == "date"
    assert formulas.result_type_of(text_field) == "long_text"
    assert formulas.result_type_of(empty_field) is None


def test_context_today_uses_organization_timezone(monkeypatch):
    monkeypatch.setattr(formulas.timezone, "now", lambda: datetime(2027, 1, 10, 23, 30, tzinfo=UTC))
    context = formulas.Context.__new__(formulas.Context)
    context.tz = ZoneInfo("Asia/Riyadh")
    assert context.today() == date(2027, 1, 11)
