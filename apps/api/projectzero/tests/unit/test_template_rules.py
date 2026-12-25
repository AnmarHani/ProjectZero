# SPDX-License-Identifier: AGPL-3.0-only

"""Golden examples for the date rules of templates.

The organization works Sunday to Thursday, its week starts on Sunday and Monday 21 December 2026 is a holiday. The
template is applied on Thursday 17 December 2026, which is both TODAY and START, and its launch variable is Sunday
31 January 2027.
"""

from datetime import date
from decimal import Decimal

import pytest

from projectzero.items.formula import Env, WeekCalendar, check, evaluate, kinds, to_text
from projectzero.items.formula.check import TemplateNames, Variable
from projectzero.items.formula.parser import parse
from projectzero.items.formula.problems import TEMPLATE
from projectzero.items.formula.text import describe, plural

pytestmark = [pytest.mark.unit, pytest.mark.feature("templates")]

APPLIED = date(2026, 12, 17)
LAUNCH = date(2027, 1, 31)
CALENDAR = WeekCalendar(holidays=[date(2026, 12, 21)])
NAMES = TemplateNames(
    [
        Variable("launch", "Launch", kinds.T_DATE),
        Variable("gap", "Gap", kinds.T_NUMBER),
        Variable("owner", "Owner", None),
    ],
    items=[1, 2, 3],
    cycles=["cycle1"],
)
LABELS = {("var", "launch"): "Launch", ("cycle", "cycle1"): "Sprint 1"}


def rule(source):
    checked = check(source, dialect=TEMPLATE, names=NAMES)
    assert checked.ok, [problem.code for problem in checked.problems]
    return checked


def run(source, variables=None, dates=None):
    checked = rule(source)
    env = Env(
        today=APPLIED,
        calendar=CALENDAR,
        dialect=TEMPLATE,
        start=APPLIED,
        variables={"launch": LAUNCH, **(variables or {})},
        dates=dates or {},
    )
    return evaluate(checked.tree, checked.type, env)


def problems(source):
    return [problem.code for problem in check(source, dialect=TEMPLATE, names=NAMES).problems]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("TODAY - 10", date(2026, 12, 7)),
        ("{{launch}} - 2 weeks", date(2027, 1, 17)),
        ("{{launch}} - 3 working days", date(2027, 1, 26)),
        ("START + 5 working days", date(2026, 12, 27)),
        ("{{launch}} + 1 month", date(2027, 2, 28)),
        ("{{launch}} + 1 month + 1 month", date(2027, 3, 28)),
        ("{{launch}} + 2 months", date(2027, 3, 31)),
        ("2028-02-29 + 1 year", date(2029, 2, 28)),
        ("{{launch}} + 5", date(2027, 2, 5)),
        ('ONWORKDAY({{launch}} + 5, "next")', date(2027, 2, 7)),
        ('ONWORKDAY({{launch}} + 5, "previous")', date(2027, 2, 4)),
        ('ONWORKDAY(MONTHEND(START + 4 months), "previous")', date(2027, 4, 29)),
        ("WEEKSTART(TODAY)", date(2026, 12, 13)),
        ("{{launch}} - 2w", date(2027, 1, 17)),
        ("{{launch}} - 3wd", date(2027, 1, 26)),
        ("{{launch}} - ٣ أيام عمل", date(2027, 1, 26)),
        ("{{launch}} + 2 أسابيع", date(2027, 2, 14)),
        ("{{launch}} + 10 days", date(2027, 2, 10)),
        ("{{cycle1.end}} + 1", None),
    ],
)
def test_golden_rules(source, expected):
    result = run(source)
    assert result.value == expected
    if expected is None:
        assert result.error == "empty"


def test_a_rule_reads_the_date_another_rule_gave():
    due = run("{{launch}} - 1 week").value
    assert due == date(2027, 1, 24)
    assert run("{{#2.due}} + 1", dates={("item", "2.due"): due}).value == date(2027, 1, 25)
    assert run("{{cycle1.end}} - 1 working day", dates={("cycle", "cycle1.end"): due}).value == date(2027, 1, 21)


def test_an_empty_variable_gives_no_date():
    result = run("{{launch}} - 1 week", variables={"launch": None})
    assert (result.value, result.error) == (None, "empty")


@pytest.mark.parametrize(
    ("gap", "expected", "error"),
    [(Decimal(3), date(2027, 2, 3), ""), (Decimal("2.5"), None, "not_whole"), (Decimal(-2), date(2027, 1, 29), "")],
)
def test_a_number_variable_moves_by_whole_days(gap, expected, error):
    result = run("{{launch}} + {{gap}}", variables={"gap": gap})
    assert (result.value, result.error) == (expected, error)


@pytest.mark.parametrize(
    ("source", "error"),
    [
        ("TODAY + 80 years", "outside_years"),
        ("{{launch}} - 30 years", "outside_years"),
        ("TODAY + 999999 days", "outside_years"),
        ("TODAY + 99999999 days", ""),
    ],
)
def test_a_date_beyond_the_years_a_template_covers_is_refused(source, error):
    result = run(source)
    assert result.value is None
    assert result.error == (error or "out_of_range")


@pytest.mark.parametrize(
    ("source", "codes"),
    [
        ("TODAY + 1.5", ["whole_days"]),
        ("TODAY - -0.5", ["whole_days"]),
        ("2027-02-30", ["no_such_day"]),
        ("2027-13-01", ["no_such_month"]),
        ("1999-12-31 + 1", ["rule_outside_years"]),
        ("{{launch}} - START", ["rule_date_minus_date"]),
        ("5 + TODAY", ["date_first"]),
        ("2 weeks + TODAY", ["duration_place"]),
        ("TODAY * 2 weeks", ["duration_place"]),
        ("WEEKSTART(2 weeks)", ["duration_place"]),
        ("-2 weeks", ["duration_place"]),
        ("2 weeks", ["duration_place"]),
        ("TODAY = 2 weeks", ["duration_place"]),
        ("{{gap}} + 1", ["rule_needs_date"]),
        ("TODAY > START", ["rule_needs_date"]),
        ("{{owner}}", ["rule_not_readable"]),
        ("{{nope}} + 1", ["unknown_variable"]),
        ("{{#9.due}}", ["unknown_item"]),
        ("{{cycle9.end}}", ["unknown_cycle"]),
        ("{{#2.end}}", ["unknown_template_ref"]),
        ("{Budget} + 1", ["rule_single_brace"]),
        ("SUMCHILDREN({{gap}})", ["unknown_function"]),
        ("TODAY + 3 fortnights", ["unknown_length"]),
        ("TODAY + 1.5 weeks", ["whole_length"]),
        ("إطلاق + 2", ["rule_name_without_braces"]),
        ("TODAY + {{launch}}", ["rule_date_minus_date"]),
        ("TODAY + " + "1 + " * 80 + "1", ["rule_too_long"]),
    ],
)
def test_rules_that_are_refused(source, codes):
    assert problems(source) == codes


def test_every_refusal_has_a_text_in_both_languages():
    for source in (
        "TODAY + 1.5",
        "2027-02-30",
        "2 weeks",
        "{{nope}}",
        "TODAY" + " + 1" * 70,
        "(" * 13 + "1" + ")" * 13,
    ):
        for problem in check(source, dialect=TEMPLATE, names=NAMES).problems:
            assert "{" not in problem.message("en") and "{" not in problem.message("ar")


def test_a_rule_says_what_it_reads():
    checked = rule('ONWORKDAY({{launch}} + 5, "next") + 0 * 0')
    assert [(one.kind, one.id) for one in checked.inputs] == [("var", "launch")]
    checked = rule("MAX({{#2.due}}, {{cycle1.end}}) + 1")
    assert {(one.kind, one.id) for one in checked.inputs} == {("item", "2.due"), ("cycle", "cycle1.end")}
    assert rule("TODAY - 1").uses_today
    assert not rule("START - 1").uses_today


@pytest.mark.parametrize(
    "source",
    [
        "TODAY - 10",
        "{{launch}} - 3 working days",
        "{{launch}} + 1 month + 1 month",
        "2028-02-29 + 1 year",
        'ONWORKDAY(MONTHEND(START + 4 months), "previous")',
        "{{#2.due}} + 1 day",
        "{{cycle1.start}} - 2 weeks",
    ],
)
def test_a_rule_is_written_back_as_it_reads(source):
    tree = rule(source).tree
    written = to_text(tree, lambda kind, id: None)
    assert _shape(parse(written, TEMPLATE)) == _shape(parse(source, TEMPLATE))


def test_lengths_are_written_back_in_english_whatever_they_were_typed_in():
    assert to_text(rule("{{launch}} - ٣ أيام عمل").tree, None) == "{{launch}} - 3 working days"
    assert to_text(rule("{{launch}} + 1 أسبوع").tree, None) == "{{launch}} + 1 week"


@pytest.mark.parametrize(
    ("source", "english", "arabic"),
    [
        ("{{launch}} - 2 weeks", "2 weeks before Launch.", "أسبوعان قبل Launch."),
        ("{{launch}}", "On Launch.", "في Launch."),
        ("START + 1 day", "1 day after the start date chosen when the template is applied.", None),
        (
            'ONWORKDAY({{#3.due}} + 5, "next")',
            "5 days after the due date of work item 3, or the next working day if that is a day off.",
            "5 أيام بعد تاريخ الاستحقاق لعنصر العمل 3، أو يوم العمل التالي إن كان ذلك يوم عطلة.",
        ),
        ("{{cycle1.end}} - 11 working days", "11 working days before the end of cycle Sprint 1.", None),
        ("{{#1.start}} + 100 days", None, "100 يوم بعد تاريخ البدء لعنصر العمل 1."),
        ("{{launch}} - 11 days", None, "11 يومًا قبل Launch."),
    ],
)
def test_a_picked_rule_is_described_in_a_sentence(source, english, arabic):
    tree = rule(source).tree
    if english:
        assert describe(tree, lambda kind, key: LABELS.get((kind, key)), "en") == english
    if arabic:
        assert describe(tree, lambda kind, key: LABELS.get((kind, key)), "ar") == arabic


@pytest.mark.parametrize(
    "source", ["{{launch}} + 1 month + 1 month", "MONTHEND(TODAY)", "{{launch}} + {{gap}}", "TODAY + -2"]
)
def test_a_rule_written_by_hand_has_no_sentence(source):
    assert describe(rule(source).tree, lambda kind, key: None, "en") is None


@pytest.mark.parametrize(
    ("count", "form"), [(1, "one"), (2, "two"), (3, "few"), (10, "few"), (11, "many"), (99, "many"), (100, "other")]
)
def test_counts_take_the_plural_forms_arabic_has(count, form):
    assert plural(count) == form


def test_formula_fields_keep_their_own_rules():
    field_problems = [problem.code for problem in check("TODAY() + 1").problems]
    assert field_problems == ["date_plus_number"]
    assert [problem.code for problem in check("{{launch}}").problems] == ["double_brace"]
    assert [problem.code for problem in check("TODAY").problems] == ["call_needs_parentheses"]


def _shape(node):
    """The tree without where each part was typed."""
    if isinstance(node, dict):
        return {key: _shape(value) for key, value in node.items() if key not in ("at", "op_at")}
    if isinstance(node, list):
        return [_shape(value) for value in node]
    return node
