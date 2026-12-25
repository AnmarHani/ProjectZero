# SPDX-License-Identifier: AGPL-3.0-only

import json
from pathlib import Path

import pytest

from projectzero.core.errors import Invalid
from projectzero.forms import definition, quiz, ready_made, rules, values
from projectzero.tests.form_kit import item

pytestmark = [pytest.mark.unit, pytest.mark.feature("forms")]

# The web app is tested with the same cases.
CASES = json.loads((Path(__file__).parents[1] / "form_rules.json").read_text(encoding="utf-8"))
NOBODY = {"people": lambda ids: set(), "files": lambda question, ids: set()}


def rule(conditions, match="all"):
    return {
        "match": match,
        "conditions": [{"question": question, "op": op, "value": value} for question, op, value in conditions],
    }


def checked(*items, **values):
    return definition.clean({"title": "A form", **values, "items": list(items)})


def problems(*items, who="signed_in", anonymous=False, **values):
    found = definition.problems(checked(*items, **values), {"who": who, "anonymous": anonymous})
    return [(problem["item"], problem["code"]) for problem in found]


def read(question, value):
    """What is kept of this answer, or the code of what is wrong with it."""
    kept, wrong = values.read(checked(question), {question["id"]: value}, **NOBODY)
    return wrong.get(question["id"], kept.get(question["id"]))


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["about"])
def test_rules(case):
    items = []
    for each in case["items"]:
        each = {**each}
        match = each.pop("match", "all")
        for name in ("show_if", "end_if"):
            each[name] = rule(each[name], match) if name in each else None
        items.append(each)
    assert rules.shown(items, case["values"]) == case["shown"]


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        {"unknown": 1},
        {"title": 7},
        {"title": "x" * 301},
        {"title": "\ud800"},
        {"language": "de"},
        {"color": "red"},
        {"color": "#12345"},
        {"paging": True},
        {"items": {}},
        {"items": [None]},
        {"items": [{"id": "one1", "type": "password"}]},
        {"items": [{"id": "one1", "type": ["choice"]}]},
        {"items": [{"id": "one1", "type": "short_text", "options": []}]},
        {"items": [{"type": "short_text"}]},
        {"items": [{"id": "1two", "type": "short_text"}]},
        {"items": [{"id": "a' or 1", "type": "short_text"}]},
        {"items": [item("one1", "short_text"), item("one1", "short_text")]},
        {"items": [item("one1", "short_text")] * 201},
        {"items": [item("one1", "choice", options=[{"id": "other", "label": "x"}])]},
        {"items": [item("one1", "choice", options=[{"id": "same", "label": "x"}, {"id": "same", "label": "y"}])]},
        {"items": [item("one1", "number", low=float("nan"))]},
        {"items": [item("one1", "number", low="1")]},
        {"items": [item("one1", "date", low="2027-1-1")]},
        {"items": [item("one1", "stars", high=11)]},
        {"items": [item("one1", "short_text", show_if={"match": "all", "conditions": [{"op": "is"}]})]},
        {"items": [item("one1", "short_text", show_if=rule([["one1", "matches", "x"]]))]},
        {"items": [item("one1", "short_text", show_if=rule([["one1", "is", {"x": 1}]]))]},
        {"items": [item("one1", "section", required=True)]},
        {"end": {"text": "x", "script": "y"}},
    ],
)
def test_a_draft_holds_only_what_a_form_is_made_of(bad):
    with pytest.raises(Invalid):
        definition.clean(bad)


def test_what_is_left_out_gets_its_usual_value():
    [question] = checked({"id": "one1", "type": "scale"})["items"]
    assert question["low"], question["high"] == (1, 5)
    assert question["required"] is False
    assert definition.clean(checked(question)) == checked(question)


def test_what_keeps_a_form_from_being_published():
    assert definition.problems(definition.empty("en"), {"who": "signed_in", "anonymous": False}) == [
        {"item": None, "code": "no_title"},
        {"item": None, "code": "no_questions"},
    ]
    one = item("one1", "short_text")
    assert problems(one) == []
    assert problems(item("part", "section")) == [(None, "no_questions")]
    assert problems(item("one1", "short_text", "")) == [("one1", "no_question")]
    for wrong in ("javascript:alert(1)", "www.example.com", "https://", "https://example.com:abc", "https://a b.com"):
        assert problems(one, end={"url": wrong}) == [(None, "end_url")], wrong
    assert problems(one, end={"url": "https://example.com:8080/a?b=c#d"}) == []
    assert problems(item("two2", "choice", options=[{"id": "blue1", "label": "Blue"}])) == [("two2", "few_options")]
    twice = [{"id": "blue1", "label": "Blue"}, {"id": "blue2", "label": "blue"}]
    assert problems(item("two2", "choice", options=twice)) == [("two2", "same_label")]
    assert problems(item("two2", "number", low=3, high=2)) == [("two2", "range")]
    assert problems(item("two2", "person"), who="anybody") == [("two2", "needs_sign_in")]
    assert problems(item("two2", "file"), anonymous=True) == [("two2", "anonymous_file")]


def test_a_rule_asks_only_about_earlier_questions():
    first = item("one1", "choice")
    asks = lambda question, op="is", value=None: item("two2", "short_text", show_if=rule([[question, op, value]]))  # noqa: E731
    assert problems(first, asks("one1", value=["blue1"])) == []
    assert problems(asks("one1", value=["blue1"]), first) == [("two2", "rule_order")]
    assert problems(first, asks("two2", value="x")) == [("two2", "rule_order")]
    assert problems(first, asks("gone")) == [("two2", "rule_order")]
    assert problems(first, asks("one1", value=["pink1"])) == [("two2", "rule_value")]
    assert problems(first, asks("one1", value=["other"])) == [("two2", "rule_value")]
    assert problems(first, asks("one1", "at_least", 3)) == [("two2", "rule_value")]
    ends = item("one1", "yes_no", end_if=rule([["one1", "is", False]]))
    assert problems(ends, item("two2", "short_text")) == []


@pytest.mark.parametrize(
    ("question", "value", "result"),
    [
        (item("one1", "short_text"), "  a \n b ", "a b"),
        (item("one1", "short_text"), "a\x00\x07b", "ab"),
        (item("one1", "short_text"), 7, "text"),
        (item("one1", "short_text"), "\ud800", "text"),
        (item("one1", "short_text", longest=3), "four", "too_long"),
        (item("one1", "short_text", shortest=3), "ab", "too_short"),
        (item("one1", "short_text", pattern="digits"), "12a", "digits"),
        (item("one1", "short_text", pattern="digits"), "٣٤", "٣٤"),
        (item("one1", "short_text", pattern="letters"), "Müller عمر", "Müller عمر"),
        (item("one1", "long_text"), "a\r\nb", "a\nb"),
        (item("one1", "long_text"), "ع" * 40_000, "too_long"),
        (item("one1", "choice"), "blue1", "blue1"),
        (item("one1", "choice"), "pink1", "option"),
        (item("one1", "choice"), ["blue1"], "option"),
        (item("one1", "choice"), {"other": "Pink"}, "option"),
        (item("one1", "choice", other=True), {"other": " Pink "}, {"other": "Pink"}),
        (item("one1", "choice", other=True), {"other": " "}, "other"),
        (item("one1", "choice", other=True), {"other": "Pink", "more": 1}, "option"),
        (item("one1", "choices"), ["blue1", "gold1"], ["blue1", "gold1"]),
        (item("one1", "choices"), ["blue1", "blue1"], "option"),
        (item("one1", "choices"), "blue1", "option"),
        (item("one1", "choices", low=2), ["blue1"], "too_few"),
        (item("one1", "choices", high=1), ["blue1", "gold1"], "too_many"),
        (item("one1", "yes_no"), False, False),
        (item("one1", "yes_no"), 0, "option"),
        (item("one1", "number"), 2.5, 2.5),
        (item("one1", "number"), True, "number"),
        (item("one1", "number"), "3", "number"),
        (item("one1", "number"), float("nan"), "number"),
        (item("one1", "number"), 10**16, "number"),
        (item("one1", "number", whole=True), 2.5, "whole"),
        (item("one1", "number", low=3), 2, "too_small"),
        (item("one1", "number", high=3), 4, "too_large"),
        (item("one1", "scale"), 0, "too_small"),
        (item("one1", "scale", low=0, high=10), 0, 0),
        (item("one1", "stars"), 0, "too_small"),
        (item("one1", "stars", high=3), 4, "too_large"),
        (item("one1", "date"), "2027-02-28", "2027-02-28"),
        (item("one1", "date"), "2027-02-30", "date"),
        (item("one1", "date"), "20270228", "date"),
        (item("one1", "date", low="2027-01-01"), "2026-12-31", "too_early"),
        (item("one1", "time"), "23:59", "23:59"),
        (item("one1", "time"), "24:00", "time"),
        (item("one1", "ranking"), ["gold1", "blue1", "green1"], ["gold1", "blue1", "green1"]),
        (item("one1", "ranking"), ["gold1", "blue1"], "order"),
        (item("one1", "ranking"), [{}, [], 1], "order"),
        (item("one1", "email"), "sara@example.com", "sara@example.com"),
        (item("one1", "email"), "sara@", "email"),
        (item("one1", "phone"), "+49 30 / 1234-56", "+49 30 / 1234-56"),
        (item("one1", "phone"), "()()()", "phone"),
        (item("one1", "link"), "https://example.com/a", "https://example.com/a"),
        (item("one1", "link"), "javascript:alert(1)", "link"),
        (item("one1", "file"), ["no file"], "option"),
        (item("one1", "file"), ["6f1c1d5e-0000-4000-8000-000000000000"], "file"),
        (item("one1", "person"), "6f1c1d5e-0000-4000-8000-000000000000", "person"),
        (item("one1", "person"), {"id": 1}, "option"),
    ],
)
def test_answers(question, value, result):
    assert read(question, value) == result


def test_a_table():
    lines = {name: [{"id": f"{name}{n}", "label": f"{name} {n}"} for n in (1, 2)] for name in ("rows", "columns")}
    table = item("one1", "table", **lines)
    assert read(table, {"rows1": "columns2"}) == {"rows1": "columns2"}
    assert read({**table, "required": True}, {"rows1": "columns2"}) == "rows"
    assert read(table, {"rows9": "columns2"}) == "option"
    assert read(table, {"rows1": ["columns2"]}) == "option"
    assert read({**table, "several": True}, {"rows1": ["columns2", "columns1"]}) == {"rows1": ["columns2", "columns1"]}


def test_what_was_hidden_is_left_out_and_never_required():
    form = checked(
        item("one1", "yes_no"),
        item("two2", "short_text", required=True, show_if=rule([["one1", "is", True]])),
    )
    assert values.read(form, {"one1": False, "two2": "secret", "nine": 1}, **NOBODY) == ({"one1": False}, {})
    assert values.read(form, {"one1": True}, **NOBODY) == ({"one1": True}, {"two2": "required"})
    # A wrong answer to a hidden question is nobody's business either.
    assert values.read(form, {"one1": False, "two2": 7}, **NOBODY) == ({"one1": False}, {})


def test_points():
    form = checked(
        item("one1", "choice", right=["blue1"], points=2),
        item("two2", "choices", right=["blue1", "gold1"]),
        item("text", "short_text", right=["Paris"]),
        item("free", "short_text"),
        quiz="at_once",
    )
    result = quiz.result(form, {"one1": "blue1", "two2": ["gold1", "blue1"], "text": "paris", "free": "x"})
    assert (result["score"], result["most"]) == (4, 4)
    result = quiz.result(form, {"one1": "gold1", "two2": ["gold1"]})
    assert (result["score"], result["most"]) == (0, 4)
    assert set(result["questions"]) == {"one1", "two2", "text"}


def test_the_right_answers_stay_on_the_server():
    form = checked(item("one1", "choice", right=["blue1"]), quiz="later", end={"url": "https://example.com/x"})
    seen = json.dumps(definition.shown_to_all(form))
    assert "right" not in seen and "example.com" not in seen


@pytest.mark.parametrize("locale", ["en", "ar"])
@pytest.mark.parametrize("key", ready_made.EXAMPLES)
def test_every_example_can_be_published(key, locale):
    form = ready_made.form(key, locale)
    who = {"who": "signed_in", "anonymous": False} | ready_made.settings(key)
    assert definition.problems(form, who) == []
    assert definition.questions(form)
