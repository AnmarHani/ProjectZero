# SPDX-License-Identifier: AGPL-3.0-only

"""A formula is only ever read by our own parser and walked by our own interpreter.

Random input never raises anything but a formula problem and never exceeds the limits. These tests run
for every dialect the language has.
"""

import random
import re
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from projectzero.items import formula
from projectzero.items.formula import Env, FieldInput, FieldTable, FormulaError, Result, check, evaluate, kinds
from projectzero.items.formula.check import TemplateNames, Variable
from projectzero.items.formula.functions import DIALECTS, FUNCTIONS
from projectzero.items.formula.parser import depth, parse, size
from projectzero.items.formula.problems import LIMITS, TEMPLATE

pytestmark = [pytest.mark.unit, pytest.mark.feature("formulas")]

TABLE = FieldTable(
    [
        FieldInput("b", "Budget", kinds.money("SAR")),
        FieldInput("u", "USD", kinds.money("USD")),
        FieldInput("h", "Hours", kinds.T_NUMBER),
        FieldInput("k", "Kickoff", kinds.T_DATE),
        FieldInput("a", "Done", kinds.T_CHECKBOX),
        FieldInput("n", "Notes", kinds.T_TEXT),
    ]
)
ENV = Env(
    today=date(2027, 1, 10),
    fields={
        "b": Decimal("99999999999999"),
        "u": Decimal("1"),
        "h": Decimal("0"),
        "k": date(9999, 12, 31),
        "n": "x" * 9_000,
    },
    children={("field", "h"): [Decimal("1E+13")] * 50},
    start=date(2027, 1, 10),
    variables={"launch": date(9999, 12, 31), "weeks": Decimal("99999999999999")},
    dates={("item", "1.due"): date(1, 1, 1)},
)
NAMES = TemplateNames(
    [Variable("launch", "Launch", kinds.T_DATE), Variable("weeks", "Weeks", kinds.T_NUMBER)], items=[1], cycles=["c1"]
)
PIECES = [
    *FUNCTIONS,
    *["(", ")", ",", "+", "-", "*", "/", "&", "=", "<>", "<", ">=", "  ", "\u200f", "،", "×"],
    *["0", "1", "9999999999999", "0.5", "٣", "TRUE", "FALSE", '"days"', '"months"', '"next"', '"a"', '""'],
    *["{Budget}", "{USD}", "{Hours}", "{Kickoff}", "{Done}", "{Notes}", "{Due date}", "{Priority}", "{#b}", "{x"],
    *["}", "{{", '"', "#", "__import__", "os.system", "eval", ";", "\n"],
    *["{{launch}}", "{{weeks}}", "{{#1.due}}", "{{#2.start}}", "{{c1.end}}", "{{x}}", "}}", "TODAY", "START"],
    *[" 2 weeks", " 3 working days", " 1 month", " 80 years", "2027-02-30", "2028-02-29", " 1.5 d", " أيام", "wd"],
]


@pytest.mark.parametrize("dialect", DIALECTS)
def test_random_input_gives_a_result_or_a_problem_and_nothing_else(dialect):
    picker = random.Random(306)
    for _ in range(4_000):
        source = "".join(picker.choice(PIECES) for _ in range(picker.randint(0, 24)))
        checked = check(source, TABLE, dialect=dialect, names=NAMES)
        assert checked.ok == (not checked.problems)
        for problem in checked.problems:
            assert 0 <= problem.start <= problem.end <= max(len(source), 1)
            assert problem.message("en") and problem.message("ar")
        if checked.ok:
            limits = LIMITS[dialect]
            assert size(checked.tree) <= limits.nodes and depth(checked.tree) <= limits.depth
            result = evaluate(checked.tree, checked.type, replace(ENV, dialect=dialect))
            assert isinstance(result, Result)
            assert result.value is not None or result.error in ("", *formula.values.CODES)


@pytest.mark.parametrize("dialect", DIALECTS)
@pytest.mark.parametrize(
    ("source", "code"),
    [
        ("(" * 1_000 + "1" + ")" * 1_000, "too_long"),
        ("(" * 600 + "1" + ")" * 600, "too_deep"),
        ("-" * 1_500 + "1", "too_deep"),
        ("ABS(" * 300 + "1" + ")" * 300, "too_deep"),
        ("+".join(["1"] * 999), "too_many_parts"),
        ("x" * 5_000, "too_long"),
    ],
)
def test_limits_hold_without_running_out_of_stack(dialect, source, code):
    # A template rule is held to shorter limits, and its texts say so.
    limits = LIMITS[dialect]
    code = limits.code("too_long" if len(source) > limits.length else code)
    with pytest.raises(FormulaError) as stopped:
        parse(source, dialect)
    assert stopped.value.problem.code == code
    assert [problem.code for problem in check(source, TABLE, dialect=dialect).problems] == [code]


def test_template_rules_hit_their_own_limits():
    assert [p.code for p in check("TODAY + " + "1 + " * 150 + "1", dialect=TEMPLATE).problems] == ["rule_too_long"]
    assert [p.code for p in check("TODAY" + " + 1" * 60, dialect=TEMPLATE).problems] == ["rule_too_many_parts"]
    assert [p.code for p in check("(" * 13 + "TODAY" + ")" * 13, dialect=TEMPLATE).problems] == ["rule_too_deep"]
    assert check("TODAY" + " + 1" * 58, dialect=TEMPLATE).ok
    assert check("(" * 11 + "TODAY" + ")" * 11, dialect=TEMPLATE).ok


def test_long_sums_stay_flat_under_the_depth_limit():
    source = " + ".join(["{Hours}"] * 200)
    checked = check(source, TABLE)
    assert checked.ok
    assert depth(checked.tree) == 2


def test_field_limits_match_before_and_after_storage():
    assert check("1".ljust(formula.MAX_LENGTH)).ok
    assert check("+".join(["1"] * (formula.MAX_NODES - 1))).ok
    assert check("+".join(["1"] * formula.MAX_NODES)).problems[0].code == "too_many_parts"
    source = "ABS(" * (formula.MAX_DEPTH - 1) + "1" + ")" * (formula.MAX_DEPTH - 1)
    checked = check(source)
    assert checked.ok and depth(checked.tree) == formula.MAX_DEPTH
    assert formula.recheck(checked.tree).ok
    for too_deep in (f"ABS({source})", f"1 + {source}"):
        assert check(too_deep).problems[0].code == "too_deep"


def test_a_stored_tree_beyond_the_limits_is_refused():
    deep = {"k": "num", "v": "1", "at": [0, 1]}
    for _ in range(formula.MAX_DEPTH + 1):
        deep = {"k": "neg", "arg": deep, "at": [0, 1]}
    assert [problem.code for problem in formula.recheck(deep, TABLE).problems] == ["too_deep"]


def test_huge_intermediate_values_give_no_value_instead_of_hanging():
    checked = check("SUMCHILDREN({Hours}) * SUMCHILDREN({Hours}) * {Budget}", TABLE)
    assert checked.ok
    assert evaluate(checked.tree, checked.type, ENV).error == "out_of_range"
    checked = check("{Notes} & {Notes} & CONCAT({Notes}, {Notes})", TABLE)
    assert evaluate(checked.tree, checked.type, ENV).error == "out_of_range"
    checked = check("WORKDAY({Kickoff}, 100000)", TABLE)
    assert evaluate(checked.tree, checked.type, ENV).error == "out_of_range"


def test_the_language_never_runs_or_builds_code():
    package = Path(formula.__file__).parent
    forbidden = re.compile(
        r"\b(eval|exec|compile|__import__|importlib|getattr|setattr|globals|locals|pickle|marshal|subprocess|"
        r"os\.system|connection|cursor|RawSQL|format_map|Template)\b|\.(raw|extra)\("
    )
    for path in sorted(package.glob("*.py")):
        found = [
            (number, line.strip())
            for number, line in enumerate(path.read_text().splitlines(), 1)
            if forbidden.search(line) and not line.lstrip().startswith("#")
        ]
        assert not found, (path.name, found)
