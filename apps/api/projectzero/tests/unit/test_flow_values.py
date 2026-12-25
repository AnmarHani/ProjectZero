# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The language of `{{ }}`: what a flow may read, and that hostile text stays text."""

import json
import time
from itertools import product

import pytest

from projectzero.auto.flow import values
from projectzero.auto.registry import Bad

pytestmark = pytest.mark.unit

TASK = {"title": " Go live ", "assignees": [{"name": "Sara"}, {"name": "Omar"}], "points": 3}
DATA = {"trigger": {"task": TASK}, "steps": {"n2": {"tasks": [{"id": 1, "tags": ["a"]}, {"id": 2}]}}}


def render(value, data=DATA):
    return values.render(value, lambda path: values.follow(data, path))


@pytest.mark.parametrize(
    "text, wanted",
    [
        ("{{ trigger.task.points }}", 3),
        ("P{{ trigger.task.points }}", "P3"),
        ("{{ trigger.task.title | trim | upper }}", "GO LIVE"),
        ("{{ trigger.task.assignees[1].name }}", "Omar"),
        ('{{ trigger.task.nothing.deeper | default: "none" }}', "none"),
        ("{{ trigger.task.points | plus: 2 | times: 2 }}", 10),
        # Beyond the examples of the design.
        ("{{trigger.task.assignees}}", TASK["assignees"]),
        ("{{ trigger.task.assignees.name }}", ["Sara", "Omar"]),
        ("To {{ trigger.task.assignees.name }}", "To Sara, Omar"),
        ('{{ trigger.task.assignees.name | join: " and " }}', "Sara and Omar"),
        ('{{ trigger["task"]["points"] }}', 3),
        ("{{ trigger.task.assignees[9].name }}", None),
        ("a{{ trigger.task.nothing }}b", "ab"),
        ("{{ steps.n2.tasks | count }}", 2),
        ("{{ steps.n2.tasks | last }}", {"id": 2}),
        ("{{ steps.n2.tasks.id | first }}", 1),
        ('{{ "a|b }}" }}', "a|b }}"),
        ('{{ trigger.task.assignees.name | join: "\\n" }}', "Sara\nOmar"),
        (r'{{ "say \"hi\" \\" }}', 'say "hi" \\'),
        ('{{ "2, 3 ,4" | split: "," }}', ["2", "3", "4"]),
        ('{{ trigger.task.title | trim | replace: "Go", "Went" }}', "Went live"),
        ("{{ trigger.task.title | trim | cut: 3 }}", "Go…"),
        ("{{ trigger.task.points | divide: 0 }}", None),
        ("{{ trigger.task.points | divide: 2 | round: 0 }}", 2),
        ("{{ trigger.task.points | minus: 0.5 }}", 2.5),
        ('{{ "2030-01-31" | add_days: 1 }}', "2030-02-01"),
        ('{{ "2030-01-31" | date: "D.M.YY" }}', "31.1.30"),
        ('{{ "2030-01-31" | add_days: 999999999 }}', None),
        ("{{ trigger.task.points | json }}", "3"),
        ("""{{ '{"a": [1]}' | from_json }}""", {"a": [1]}),
        ('{{ "{" | from_json }}', None),
        ("no expression }} {", "no expression }} {"),
    ],
)
def test_what_an_expression_gives(db, text, wanted):
    found = render(text)
    assert found == wanted and type(found) is type(wanted)


@pytest.mark.parametrize(
    "text, code",
    [
        ("{{ broken", "bad_expression"),
        ("{{ }}", "bad_expression"),
        ("{{ a b }}", "bad_expression"),
        ("{{ a.b. }}", "bad_expression"),
        ("{{ a[-1] }}", "bad_expression"),
        ("{{ a() }}", "bad_expression"),
        ("{{ a.b | default }}", "bad_filter_value"),
        ('{{ a | cut: "3" }}', "bad_filter_value"),
        ("{{ a | cut: 1, 2 }}", "bad_filter_value"),
        ("{{ a | eval }}", "unknown_filter"),
        ("{{ a | __class__ }}", "unknown_filter"),
        ("{{ " + "a" * 5000 + " }}", "bad_expression"),
        ("{{ a" + ".b" * 60 + " }}", "bad_expression"),
        ("{{ a }}" * 201, "too_many_expressions"),
        ("{{ a }}" * 50000, "too_many_expressions"),
    ],
)
def test_what_cannot_be_read(text, code):
    with pytest.raises(Bad) as refused:
        values.parse(text)
    assert refused.value.code == code


def test_nothing_but_the_data_can_be_reached():
    for path in ("trigger.__class__", "trigger.task.keys", "trigger.task.title.upper", "trigger.task.points.real"):
        assert render("{{ %s }}" % path) is None


def test_a_result_is_never_read_again():
    data = {"trigger": {"text": "{{ trigger.secret }} {{ broken", "secret": "s"}}
    assert render("{{ trigger.text }}", data) == data["trigger"]["text"]
    assert render("a {{ trigger.text }}", data) == "a " + data["trigger"]["text"]
    assert render({"{{ trigger.secret }}": ["{{ trigger.secret }}"]}, data) == {"{{ trigger.secret }}": ["s"]}


def test_results_have_a_limit():
    data = {"trigger": {"long": "x" * 60000, "list": ["x" * 1000] * 300}}
    for text in (
        "{{ trigger.long }}{{ trigger.long }}",
        "{{ trigger.list }}",
        '{{ trigger.long | replace: "x", "xxxxxxxxxx" }}',
        '{{ trigger.list | join: "" }}',
    ):
        with pytest.raises(Bad) as refused:
            render(text, data)
        assert refused.value.code == "value_too_large"


ODD = (
    *(None, "", "x", [], {}, [[], {}, None, "a"], {"a": [1]}, True, 0, -1.5, 1e308, 10**29, "9" * 40, "٣", "\u2028"),
    *("9999-12-31", "0001-01-01", "9999-12-31T23:59:59+00:00", "0001-01-01T00:00:00+14:00", "9999-12-31T23:59"),
)
ODD_ARGUMENTS = {int: (0, 1, -1, 1000, -1000, 10**15 - 1), str: ("", ",", "YYYY-MM-DD"), float: (0.1,), bool: (True,)}


@pytest.mark.parametrize("name", values.FILTERS)
def test_no_filter_breaks(workspace, name):
    """What comes from outside can be anything. A run must never end on it without a word."""
    _, kinds = values.FILTERS[name]
    choices = [
        [each for kind in (wanted if isinstance(wanted, tuple) else (wanted,)) for each in ODD_ARGUMENTS[kind]]
        for wanted in kinds
    ]
    for value in ODD:
        for given in product(*choices):
            expression = values.Expression(None, value, ((name, given),))
            try:
                values.limited(values._evaluate(expression, None))
            except Bad as bad:
                assert bad.code == "value_too_large", (value, given)


def test_all_values_of_a_step_have_a_limit_together():
    data = {"trigger": {"text": "x" * 60000}}
    assert len(render(["{{ trigger.text }}"] * 4, data)) == 4
    with pytest.raises(Bad) as refused:
        render({"rows": [{"value": "{{ trigger.text }}"}] * 5}, data)
    assert refused.value.code == "value_too_large"


def test_hostile_text_takes_no_time():
    began = time.monotonic()
    for text in (
        "{{" * 30000,
        '{{ "' + "\\" * 60000,
        "{{ a" + " " * 60000,
        "{{ a" + "[0]" * 20000,
        "{{ a" + " | trim" * 9000,
    ):
        with pytest.raises(Bad):
            values.parse(text)
    # As many filters as fit are done once each.
    assert render("{{ trigger.task.title " + "| trim" * 250 + " }}") == "Go live"
    assert time.monotonic() - began < 2


def test_data_from_outside():
    deep = json.loads("[" * 500 + "]" * 500)
    kept = values.storable({"deep": deep, "zero": "a\0b", "half": "\ud800", "big": 10**400, "none": float("nan")})
    assert kept["zero"] == "ab" and kept["none"] is None and json.dumps(kept).encode()
    assert kept["half"] == "?" and len(kept["big"]) == 40
    for text in ("[" * 100000, "NaN", '{"a": Infinity}', ""):
        with pytest.raises(ValueError):
            values.read_json(text)


def test_what_is_too_large_is_cut_and_marked():
    small = {"a": [1, 2, {"b": "c"}]}
    assert values.clip(small) == small
    for large in ({"text": "ä" * 400000}, {"list": [{"n": i, "t": "x" * 300} for i in range(5000)]}):
        kept = values.clip(large)
        assert kept["_cut"] is True and values.weight(kept) <= values.MOST_DATA
    many = {str(i): "x" * 1000 for i in range(5000)}
    assert values.weight(values.clip(many)) <= values.MOST_DATA
