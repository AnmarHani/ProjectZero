# SPDX-License-Identifier: AGPL-3.0-only

"""Golden examples for the formula language: how a formula reads, what type it gives and what it calculates."""

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from projectzero.core.i18n import LOCALES, catalogue
from projectzero.items import formula
from projectzero.items.formula import Choice, Env, FieldInput, FieldTable, WeekCalendar, check, evaluate, kinds, to_text
from projectzero.items.formula.parser import parse

pytestmark = [pytest.mark.unit]

FIELDS = [
    FieldInput("b", "Budget", kinds.money("SAR")),
    FieldInput("s", "Spent", kinds.money("SAR")),
    FieldInput("u", "Cost in dollars", kinds.money("USD")),
    FieldInput("h", "Hours", kinds.T_NUMBER),
    FieldInput("k", "Kickoff", kinds.T_DATE),
    FieldInput("m", "Meeting", kinds.T_DATETIME),
    FieldInput("a", "Approved", kinds.T_CHECKBOX),
    FieldInput("n", "Notes", kinds.T_TEXT),
    FieldInput("c", "Category", kinds.T_OPTION),
    FieldInput("e", "Empty number", kinds.T_NUMBER),
    FieldInput("o", "Owner", None),
    FieldInput("r1", "Region", kinds.T_TEXT),
    FieldInput("r2", "region", kinds.T_TEXT),
    FieldInput("t", "Cost", kinds.T_NUMBER, names=("التكلفة",)),
]
TABLE = FieldTable(FIELDS)
NAMES = {one.id: one.name for one in FIELDS}
RIYADH = ZoneInfo("Asia/Riyadh")


def env(locale="en"):
    return Env(
        today=date(2027, 1, 10),
        tz=RIYADH,
        locale=locale,
        fields={
            "b": Decimal("1200.50"),
            "s": Decimal("300"),
            "u": Decimal("10"),
            "h": Decimal("7.5"),
            "k": date(2027, 1, 31),
            # 01:30 on 1 February in Riyadh.
            "m": datetime(2027, 1, 31, 22, 30, tzinfo=UTC),
            "a": True,
            "n": "Laptop",
            "c": Choice("opt-1", "Hardware"),
            "t": Decimal("40"),
        },
        builtins={
            "start_date": date(2027, 1, 3),
            "due_date": date(2027, 1, 14),
            "estimate": Decimal("5"),
            "logged_time": Decimal("3.5"),
            "estimated_time": Decimal("5"),
            "priority": "high",
            "status_group": "started",
        },
        children={("field", "h"): [Decimal("2"), None, Decimal("3.25")], ("builtin", "estimate"): [1, 2]},
    )


def run(source, locale="en"):
    checked = check(source, TABLE)
    assert checked.ok, [problem.code for problem in checked.problems]
    return evaluate(checked.tree, checked.type, env(locale))


def name_of(kind, id):
    return NAMES.get(id) if kind == "field" else catalogue("en", "formulas")[f"input.{id}"]


def without_places(node):
    if isinstance(node, dict):
        return {key: without_places(value) for key, value in node.items() if key not in ("at", "op_at")}
    if isinstance(node, list):
        return [without_places(value) for value in node]
    return node


# Reading


@pytest.mark.feature("formulas")
@pytest.mark.parametrize(
    ("source", "tree"),
    [
        (
            "1 + 2 * 3",
            {
                "k": "chain",
                "ops": ["+"],
                "args": [
                    {"k": "num", "v": "1"},
                    {"k": "chain", "ops": ["*"], "args": [{"k": "num", "v": "2"}, {"k": "num", "v": "3"}]},
                ],
            },
        ),
        (
            "1 - 2 + 3",
            {
                "k": "chain",
                "ops": ["-", "+"],
                "args": [{"k": "num", "v": "1"}, {"k": "num", "v": "2"}, {"k": "num", "v": "3"}],
            },
        ),
        ("-(2)", {"k": "neg", "arg": {"k": "num", "v": "2"}}),
        ("+2", {"k": "num", "v": "2"}),
        ('"say ""hi"""', {"k": "text", "v": 'say "hi"'}),
        ("true", {"k": "bool", "v": True}),
        ("round(1)", {"k": "call", "fn": "ROUND", "args": [{"k": "num", "v": "1"}]}),
        ("{  Due   date }", {"k": "ref", "name": "Due date"}),
        ("{\u200fBudget\u200f}", {"k": "ref", "name": "Budget"}),
        # Arabic digits, the Arabic decimal sign, comma and quotes, and the signs people type from other keyboards.
        ("١٢٫٥ × ٢", {"k": "chain", "ops": ["*"], "args": [{"k": "num", "v": "12.5"}, {"k": "num", "v": "2"}]}),
        ("MAX(1، 2)", {"k": "call", "fn": "MAX", "args": [{"k": "num", "v": "1"}, {"k": "num", "v": "2"}]}),
        ("“نص”", {"k": "text", "v": "نص"}),
        ("1 != 2", {"k": "cmp", "op": "<>", "args": [{"k": "num", "v": "1"}, {"k": "num", "v": "2"}]}),
        ("1 ≤ 2", {"k": "cmp", "op": "<=", "args": [{"k": "num", "v": "1"}, {"k": "num", "v": "2"}]}),
        (
            '"a" & 1 = "a1"',
            {
                "k": "cmp",
                "op": "=",
                "args": [
                    {"k": "chain", "ops": ["&"], "args": [{"k": "text", "v": "a"}, {"k": "num", "v": "1"}]},
                    {"k": "text", "v": "a1"},
                ],
            },
        ),
    ],
)
def test_reads_a_formula_into_a_tree(source, tree):
    assert without_places(parse(source)) == tree


@pytest.mark.feature("formulas")
@pytest.mark.parametrize(
    ("source", "code", "start", "end"),
    [
        ("", "empty", 0, 0),
        ("   ", "empty", 0, 3),
        ("1 +", "ends_early", 3, 3),
        ("(1 + 2", "unclosed_parenthesis", 0, 1),
        ("1 + 2)", "unopened_parenthesis", 5, 6),
        ("(1 + )", "expected_value", 5, 6),
        ("1 2", "unexpected_after", 2, 3),
        ("1 < 2 < 3", "chained_comparison", 6, 7),
        ("ROUND", "call_needs_parentheses", 0, 5),
        ("FOO(1)", "unknown_function", 0, 3),
        ("Budget", "unknown_word", 0, 6),
        ("الميزانية * 2", "name_without_braces", 0, 9),
        ('"abc', "unclosed_text", 0, 4),
        ("{Budget", "unclosed_reference", 0, 7),
        ("{}", "empty_reference", 0, 2),
        ("{{Budget}}", "double_brace", 0, 2),
        ("1 + }", "unopened_reference", 4, 5),
        ("1 # 2", "unexpected_character", 2, 3),
        ("3days", "number_then_word", 0, 2),
        ("ROUND(1 2)", "expected_comma", 8, 9),
        ("ROUND(1", "unclosed_call", 0, 5),
        ("1" * 31, "number_too_long", 0, 31),
        ("1" * 2001, "too_long", 2000, 2001),
    ],
)
def test_says_where_a_formula_cannot_be_read(source, code, start, end):
    checked = check(source, TABLE)
    assert [(problem.code, problem.start, problem.end) for problem in checked.problems] == [(code, start, end)]


# Types


@pytest.mark.feature("formulas")
@pytest.mark.parametrize(
    ("source", "type_"),
    [
        ("{Budget} + 1", "money:SAR"),
        ("{Budget} / 2", "money:SAR"),
        ("{Budget} / {Spent}", "number"),
        ("2 * {Budget}", "money:SAR"),
        ("{Kickoff}", "date"),
        ("{Meeting}", "datetime"),
        ("TODAY()", "date"),
        ("{Category}", "text"),
        ("{Priority}", "text"),
        ('{Priority} = "high"', "checkbox"),
        ("MAX({Kickoff}, TODAY())", "date"),
        ('DATEADD({Meeting}, 1, "days")', "datetime"),
        ("IF({Approved}, {Budget}, 0)", "money:SAR"),
        ("{التكلفة} * 2", "number"),
        ("{cost}", "number"),
        ("{تاريخ البدء}", "date"),
        ("{#due_date}", "date"),
        ("{#b}", "money:SAR"),
        ('{Notes} & " " & {Kickoff}', "text"),
        ("SUMCHILDREN({Budget})", "money:SAR"),
    ],
)
def test_gives_each_formula_its_type(source, type_):
    checked = check(source, TABLE)
    assert checked.ok, [problem.code for problem in checked.problems]
    assert str(checked.type) == type_


@pytest.mark.feature("formulas")
@pytest.mark.parametrize(
    ("source", "code"),
    [
        ("{Budget} + {Cost in dollars}", "mixed_currencies"),
        ("{Budget} / {Cost in dollars}", "mixed_currencies"),
        ("IF(TRUE, {Budget}, {Cost in dollars})", "mixed_currencies"),
        ("{Budget} > {Cost in dollars}", "mixed_currencies"),
        ("{Budget} * {Spent}", "money_times_money"),
        ("2 / {Budget}", "number_by_money"),
        ("{Kickoff} - {Due date}", "date_minus_date"),
        ("{Kickoff} + 1", "date_plus_number"),
        ('"a" + "b"', "plus_with_text"),
        ('{Category} < "b"', "cannot_order_options"),
        ("{Approved} > FALSE", "cannot_order_checkboxes"),
        ('{Hours} = "x"', "cannot_compare"),
        ("{Owner}", "not_readable"),
        ("{Region}", "ambiguous_name"),
        ("{Nope}", "unknown_field"),
        ("{#gone}", "unknown_field"),
        ("IF({Hours}, 1, 2)", "needs_checkbox"),
        ('IF(TRUE, 1, "x")', "results_differ"),
        ("MAX({Kickoff}, 1)", "extreme_mixed"),
        ('DATEADD({Kickoff}, 1, "fortnight")', "unknown_unit"),
        ('DATEADD({Kickoff}, {Budget}, "days")', "needs_number"),
        ('ONWORKDAY({Kickoff}, "sideways")', "unknown_direction"),
        ("DAYS({Hours}, {Kickoff})", "needs_date"),
        ("SUMCHILDREN(1 + 2)", "children_needs_reference"),
        ("SUMCHILDREN({Kickoff})", "children_needs_amount"),
        ("-{Notes}", "needs_amount"),
        ("{Notes} * 2", "needs_amount"),
        ("ROUND()", "takes_one_or_two"),
        ("TODAY(1)", "takes_none"),
        ("IF(TRUE)", "takes_two_or_three"),
        ("MIN()", "takes_some"),
        ("NOT(TRUE, FALSE)", "takes_one"),
        ("DAYS(TODAY())", "takes_two"),
        ("DATEADD(TODAY(), 1)", "takes_three"),
    ],
)
def test_refuses_what_cannot_be_calculated(source, code):
    checked = check(source, TABLE)
    assert [problem.code for problem in checked.problems] == [code]
    assert checked.type is None


@pytest.mark.feature("formulas")
def test_reports_every_problem_it_can_find_at_once():
    checked = check("{Nope} + {Owner} + {Notes} * 2", TABLE)
    assert [problem.code for problem in checked.problems] == ["unknown_field", "not_readable", "needs_amount"]


@pytest.mark.feature("formulas")
def test_a_formula_cannot_read_its_own_field_but_can_add_it_up_on_sub_items():
    assert [p.code for p in check("{Hours} + 1", TABLE, own_id="h").problems] == ["refers_to_itself"]
    assert check("SUMCHILDREN({Hours})", TABLE, own_id="h").ok


@pytest.mark.feature("formulas")
def test_a_field_the_person_cannot_see_is_unknown_to_their_formula():
    without_budget = FieldTable([one for one in FIELDS if one.id != "b"])
    checked = check("{Budget} * 2", without_budget)
    assert [problem.code for problem in checked.problems] == ["unknown_field"]
    assert "Budget" in checked.problems[0].message("en")


@pytest.mark.feature("formulas")
def test_says_what_the_formula_reads():
    checked = check("{Budget} - {Spent} + SUMCHILDREN({Hours}) + DAYS(TODAY(), {Start date}) * 0", TABLE)
    assert checked.ok
    assert set(checked.inputs) == {
        formula.Input("field", "b"),
        formula.Input("field", "s"),
        formula.Input("field", "h", via_children=True),
        formula.Input("builtin", "start_date"),
    }
    assert checked.uses_today and checked.uses_children


# Results


@pytest.mark.feature("formulas")
@pytest.mark.parametrize(
    ("source", "value"),
    [
        ("1 + 2 * 3", Decimal("7")),
        ("(1 + 2) * 3", Decimal("9")),
        ("-2 * -3", Decimal("6")),
        ("8 / 4 / 2", Decimal("1")),
        ("0.1 + 0.2 = 0.3", True),
        ("10 / 4", Decimal("2.5")),
        ("10 - 2 - 3", Decimal("5")),
        ("2 / 3", Decimal("0.666667")),
        ("-{Hours} + 10", Decimal("2.5")),
        ("{Budget} - {Spent}", Decimal("900.50")),
        ("{Budget} / 3", Decimal("400.17")),
        ("{Budget} / 3 * 3", Decimal("1200.50")),
        ("{Budget} / {Spent}", Decimal("4.001667")),
        ("ROUND(2.5)", Decimal("3")),
        ("ROUND(-2.5)", Decimal("-3")),
        ("ROUNDUP(1.21, 1)", Decimal("1.3")),
        ("ROUNDDOWN(-1.29, 1)", Decimal("-1.2")),
        ("ROUND(1234, -2)", Decimal("1200")),
        ("ROUND(0.0000005, 6)", Decimal("0.000001")),
        ("ROUNDUP(-1, -6)", Decimal("-1000000")),
        ("ABS(-3)", Decimal("3")),
        ("MIN({Hours}, {Empty number}, 9)", Decimal("7.5")),
        ('IF({Hours} > 5, "Long", "Short")', "Long"),
        ("IF({Hours} > 5, {Budget}, 0)", Decimal("1200.50")),
        ("IF(FALSE, 1 / 0, 42)", Decimal("42")),
        ("IF(TRUE, 42, 1 / 0)", Decimal("42")),
        ("AND({Approved}, {Hours} > 1)", True),
        ("OR(FALSE, NOT({Approved}))", False),
        ("AND(TRUE, {Empty number} > 0)", False),
        ("OR(FALSE, {Empty number} > 0)", False),
        ("OR({Empty number} > 0, TRUE)", True),
        ("ISBLANK({Empty number})", True),
        ("ISBLANK({Notes})", False),
        ("TODAY()", date(2027, 1, 10)),
        ("DAYS({Due date}, {Start date})", Decimal("11")),
        ("DAYS({Start date}, {Due date})", Decimal("-11")),
        # Sunday 3 to Thursday 14 January: two weeks of Sunday to Thursday.
        ("WORKDAYS({Start date}, {Due date})", Decimal("10")),
        ("WORKDAYS({Due date}, {Start date})", Decimal("-10")),
        ("WORKDAYS({Kickoff}, {Meeting})", Decimal("2")),
        ('DAYS(DATEADD({Kickoff}, 13, "months"), {Kickoff})', Decimal("394")),
        ('DATEADD({Kickoff}, 13, "months")', date(2028, 2, 29)),
        ('DATEADD({Kickoff}, 1, "month")', date(2027, 2, 28)),
        ('DATEADD({Kickoff}, -2, "weeks")', date(2027, 1, 17)),
        ('DATEADD({Kickoff}, 1, "سنة")', date(2028, 1, 31)),
        # Five working days after Sunday 31 January is Sunday 7 February; Friday 5 February moves to that Sunday.
        ("WORKDAY({Kickoff}, 5)", date(2027, 2, 7)),
        ('ONWORKDAY(DATEADD({Kickoff}, 5, "days"), "next")', date(2027, 2, 7)),
        ('ONWORKDAY(DATEADD({Kickoff}, 5, "days"), "previous")', date(2027, 2, 4)),
        ("MONTHSTART({Kickoff})", date(2027, 1, 1)),
        ("MONTHEND({Due date})", date(2027, 1, 31)),
        ("WEEKSTART({Due date})", date(2027, 1, 10)),
        ('CONCAT({Notes}, " - ", {Category}, {Empty number})', "Laptop - Hardware"),
        ('"a" & {Empty number} & "b" & 1', "ab1"),
        ("IF(FALSE, 1) & {Empty number}", ""),
        ('{Hours} & " h"', "7.5 h"),
        ('"Budget: " & {Budget}', "Budget: 1200.50 SAR"),
        ('{Approved} & ""', "TRUE"),
        ('{Category} = "hardware"', True),
        ('{Category} <> " Hardware "', False),
        ('{Priority} = "عالية"', True),
        ('{Status group} = "In progress"', True),
        ("{Priority}", "High"),
        ("SUMCHILDREN({Hours})", Decimal("5.25")),
        ("SUMCHILDREN({Estimate})", Decimal("3")),
        # Riyadh is three hours ahead, so the meeting is on 1 February there.
        ("DAYS({Meeting}, {Kickoff})", Decimal("1")),
        ("{Meeting} > {Kickoff}", True),
        ("{Meeting}", datetime(2027, 1, 31, 22, 30, tzinfo=UTC)),
        ('{Meeting} & ""', "2027-02-01 01:30"),
        ("{Notes} = “laptop”", True),
        ("IF(TRUE، ١، ٢)", Decimal("1")),
    ],
)
def test_calculates(source, value):
    result = run(source)
    assert (result.value, result.error) == (value, "")


@pytest.mark.feature("formulas")
def test_names_an_option_in_the_persons_language():
    assert run("{Priority}", "ar").value == "عالية"
    assert run('"Group: " & {Status group}', "ar").value == "Group: قيد التنفيذ"


@pytest.mark.feature("formulas")
@pytest.mark.parametrize(
    ("source", "error"),
    [
        ("{Empty number} + 1", "empty"),
        ("MAX({Empty number})", "empty"),
        ("MIN({Empty number}, {Empty number})", "empty"),
        ("SUMCHILDREN({Empty number})", "empty"),
        ("ROUND({Empty number})", "empty"),
        ("ROUNDUP(2, {Empty number})", "empty"),
        ("ROUNDDOWN({Empty number})", "empty"),
        ("ABS({Empty number})", "empty"),
        ("NOT({Empty number} = 0)", "empty"),
        ("IF(TRUE, {Empty number}, 2)", "empty"),
        ("DAYS(IF(FALSE, TODAY()), TODAY())", ""),
        ("WORKDAYS(TODAY(), IF(FALSE, TODAY()))", ""),
        ('DATEADD(TODAY(), {Empty number}, "days")', "empty"),
        ("{Hours} / 0", "divide_by_zero"),
        ("0 / 0", "divide_by_zero"),
        ("ISBLANK(1 / 0)", "divide_by_zero"),
        # An error is worse than an empty value, so it is the one that shows.
        ("{Empty number} + 1 / 0", "divide_by_zero"),
        ("{Empty number} & (1 / 0)", "divide_by_zero"),
        ("OR({Empty number} = 1, 1 / 0 = 0)", "divide_by_zero"),
        ("AND(FALSE, 1 / 0 = 0)", "divide_by_zero"),
        ("99999999999999 * 10", "out_of_range"),
        ("99999999999999.9999995", "out_of_range"),
        ("-{Budget} - 99999999998799.495", "out_of_range"),
        ("10000000000000 * 10000000000000", "out_of_range"),
        ('DATEADD({Kickoff}, 100000, "years")', "out_of_range"),
        ("ROUND(1.5, 0.5)", "bad_argument"),
        ("ROUND(1.5, 7)", "bad_argument"),
        ("ROUNDDOWN(1.5, -7)", "bad_argument"),
        ('DATEADD({Kickoff}, 1.5, "days")', "bad_argument"),
        ("IF(FALSE, 1)", ""),
    ],
)
def test_gives_no_value_rather_than_a_wrong_one(source, error):
    result = run(source)
    assert (result.value, result.error) == (None, error)


@pytest.mark.feature("formulas")
def test_a_working_week_without_working_days_gives_no_working_day():
    checked = check("WORKDAY(TODAY(), 1)", TABLE)
    result = evaluate(checked.tree, checked.type, Env(today=date(2027, 1, 10), calendar=WeekCalendar(workdays=())))
    assert (result.value, result.error) == (None, "no_working_days")


@pytest.mark.feature("formulas")
def test_an_input_of_another_kind_than_checked_gives_no_value():
    checked = check("{Hours} * 2", TABLE)
    result = evaluate(checked.tree, checked.type, Env(today=date(2027, 1, 10), fields={"h": "many"}))
    assert (result.value, result.error) == (None, "stale")


@pytest.mark.feature("formulas")
def test_holidays_are_not_working_days():
    calendar = WeekCalendar(holidays={date(2027, 1, 5)})
    assert calendar.working_days_between(date(2027, 1, 3), date(2027, 1, 14)) == 9
    assert calendar.add_working_days(date(2027, 1, 4), 1) == date(2027, 1, 6)
    assert calendar.on_working_day(date(2027, 1, 5), forward=False) == date(2027, 1, 4)
    assert WeekCalendar(workdays={0, 1, 2, 3, 4}, week_starts=0).week_start(date(2027, 1, 10)) == date(2027, 1, 4)


@pytest.mark.feature("formulas")
def test_onworkday_can_cross_multiple_holidays_in_a_one_day_working_week():
    context = env()
    context.calendar = WeekCalendar(workdays={6}, holidays={date(2027, 1, 10), date(2027, 1, 17)})
    checked = check('ONWORKDAY(TODAY(), "next")', TABLE)
    assert evaluate(checked.tree, checked.type, context).value == date(2027, 1, 24)
    context.today = date(2027, 1, 17)
    checked = check('ONWORKDAY(TODAY(), "previous")', TABLE)
    assert evaluate(checked.tree, checked.type, context).value == date(2027, 1, 3)


@pytest.mark.feature("formulas")
@pytest.mark.parametrize(
    ("source", "key", "value", "error"),
    [
        ("{Hours}", "h", Decimal("NaN"), "stale"),
        ("{Hours}", "h", True, "stale"),
        ("{Hours}", "h", Decimal("Infinity"), "stale"),
        ("{Notes}", "n", "x" * 10_001, "out_of_range"),
        ("{Meeting}", "m", datetime.min.replace(tzinfo=RIYADH), "out_of_range"),
    ],
    ids=("nan", "boolean", "infinity", "text-limit", "utc-underflow"),
)
def test_invalid_or_unstorable_values_return_a_reason(source, key, value, error):
    context = env()
    context.fields[key] = value
    checked = check(source, TABLE)
    result = evaluate(checked.tree, checked.type, context)
    assert (result.value, result.error) == (None, error)


# Writing back and dependencies


@pytest.mark.feature("formulas")
def test_a_stored_formula_shows_current_names_and_reads_back_the_same():
    sources = [
        "1 - (2 - 3)",
        "(1 - 2) - 3",
        "-(1 + 2) * -{Hours}",
        "(1 < 2) = TRUE",
        '"a" & ("b" & "c")',
        'IF({Due date} < TODAY(), "Late ""now""", {Notes})',
        "SUMCHILDREN({Budget}) / 2",
        "{التكلفة} + 1",
        'DATEADD({Kickoff}, -1, "months") > {#due_date}',
    ]
    for source in sources:
        checked = check(source, TABLE)
        assert checked.ok, source
        written = to_text(checked.tree, name_of)
        again = check(written, TABLE)
        assert without_places(again.tree) == without_places(checked.tree), (source, written)
    renamed = FieldTable([FieldInput("h", "Hours worked", kinds.T_NUMBER)])
    tree = check("{Hours} * 2", TABLE).tree
    assert to_text(tree, lambda kind, id: "Hours worked") == "{Hours worked} * 2"
    assert formula.recheck(tree, renamed).ok
    assert to_text(tree, lambda kind, id: None) == "{#h} * 2"
    assert [p.code for p in formula.recheck(tree, FieldTable([])).problems] == ["field_gone"]


@pytest.mark.feature("formulas")
def test_finds_a_loop_between_formula_fields():
    assert formula.loop_through({"a": {"b"}, "b": {"c"}, "c": {"a"}}, "a") == ["a", "b", "c"]
    assert formula.loop_through({"a": {"b"}, "b": {"c"}, "c": set()}, "a") is None
    assert formula.loop_through({"a": {"a"}}, "a") == ["a"]
    assert formula.in_order({"total": {"tax", "net"}, "tax": {"net"}, "net": {"x"}}) == ["net", "tax", "total"]
    assert formula.in_order({"a": {"b"}, "b": {"a"}, "c": set()}) == ["c", "a", "b"]


# Texts


@pytest.mark.feature("formulas")
def test_every_problem_and_result_has_a_text_in_both_languages():
    package = Path(formula.__file__).parent
    source = "\n".join(path.read_text() for path in package.glob("*.py"))
    codes = set(re.findall(r'(?:stop|problem|problem_at)\(\s*"([a-z_]+)"', source))
    codes |= set(re.findall(r'"(takes_[a-z_]+|needs_[a-z_]+|children_[a-z_]+|unknown_[a-z]+)"', source))
    assert len(codes) > 40
    for locale in LOCALES:
        texts = catalogue(locale, "formulas")
        missing = sorted(code for code in codes if f"problem.{code}" not in texts)
        assert not missing, (locale, missing)
        for code in formula.values.CODES:
            assert f"result.{code}" in texts
        for key, builtin in kinds.BUILTINS.items():
            assert f"input.{key}" in texts
            for option in builtin.options:
                assert f"option.{key}.{option}" in texts


@pytest.mark.feature("formulas")
def test_a_problem_reads_as_a_whole_sentence_in_each_language():
    problem = check("{Budget} + {Cost in dollars}", TABLE).problems[0]
    assert problem.as_json("en") == {
        "from": 9,
        "to": 28,
        "code": "mixed_currencies",
        "message": "This combines amounts in SAR and USD, and a formula uses one currency at a time.",
    }
    assert "SAR" in problem.message("ar") and "USD" in problem.message("ar")
