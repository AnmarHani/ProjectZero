# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from asgiref.sync import async_to_sync

from projectzero.ai.assistant import reader

pytestmark = [pytest.mark.unit, pytest.mark.feature("assistant")]

FIRST, SECOND = {"do": "create", "from": 1, "title": "Call"}, {"do": "create", "from": 2, "title": "Book"}
BAD = None


def read(*pieces):
    """What comes out, each with the number of the pieces that were needed for it."""
    seen, found = 0, []

    async def stream():
        nonlocal seen
        for piece in pieces:
            seen += 1
            yield piece if isinstance(piece, tuple) else (None, piece)

    async def run():
        async for waiting, step in reader.steps(stream()):
            found.append((seen, waiting or step))

    async_to_sync(run)()
    return found


def steps(text):
    """The same steps have to come out however the text is cut."""
    whole, single = ([step for _, step in read(*pieces)] for pieces in ([text], list(text)))
    assert whole == single
    return whole


def test_each_step_comes_with_its_closing_brace():
    pieces = ['{"steps": [{"do": "create", "from": 1, ', '"title": "Call"}', ", ", json.dumps(SECOND), "]}"]
    assert read(*pieces) == [(2, FIRST), (4, SECOND)]


def test_the_place_in_line_passes_through():
    assert read(("waiting", ""), json.dumps({"steps": [FIRST]})) == [(1, "waiting"), (2, FIRST)]


@pytest.mark.feature("assistant")
@pytest.mark.parametrize(
    "text, expected",
    [
        (f'{{"steps": [{json.dumps(FIRST)}, {json.dumps(SECOND)}', [FIRST, SECOND]),
        (f'{{"steps": [{json.dumps(FIRST)}, ', [FIRST]),
        (f'{{"steps": [{json.dumps(FIRST)}, {{"do": "cre', [FIRST, BAD]),
        ('{"steps": [', []),
        ("", []),
    ],
)
def test_an_answer_that_ends_early(text, expected):
    assert steps(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        f'A [draft]:\n```json\n{{"steps": [{json.dumps(FIRST)}, {json.dumps(SECOND)}]}}\n```\nTell {{me}} more.',
        f'{{"thought": "two things", "plan": {{"steps" : [{json.dumps(FIRST)},{json.dumps(SECOND)}], "count": 2}}}}',
        f"[{json.dumps(FIRST)}, {json.dumps(SECOND)}]",
        f"{json.dumps(FIRST)}\n{json.dumps(SECOND)}",
    ],
)
def test_around_the_steps_may_stand_anything(text):
    assert steps(text) == [FIRST, SECOND]


@pytest.mark.parametrize("text", ["I would call {the shop} [today].", '{"steps": []}', '{"days": 7}', "}]}{[", '"'])
def test_no_step_at_all(text):
    assert steps(text) == []


@pytest.mark.parametrize(
    "step",
    [
        '"call the shop"',
        "7",
        '["create"]',
        "{}",
        '{"title": "No kind"}',
        '{"do": 5}',
        '{"do": "create", "from": "1"}',
        '{"do": "create", "from": 1.5}',
        '{"do": "create", "from": true}',
        '{"do": "create", "title": ["a"]}',
        '{"do": "create", "who": {"name": "Sara"}}',
        '{"do": "create", "labels": "fair"}',
        '{"do": "create", "labels": ["fair", 1]}',
        '{"do": "create" "from": 1}',
        "{'do': 'create'}",
        '{"do": "create", "title": "The "big" van"}',
        '{"do": "create", "title": "Call}',
        '{"do": "create", "title": "Call"',
        '{"do": "create", "title": ' + "[" * 5000 + "]" * 5000 + "}",
    ],
)
def test_what_is_no_step_costs_only_itself(step):
    for between in (", ", ",\n", ","):
        text = between.join((json.dumps(FIRST), step, json.dumps(SECOND)))
        assert steps(f'{{"steps": [{text}]}}') == [FIRST, BAD, SECOND]


def test_a_line_break_inside_a_text():
    assert steps('{"steps": [{"do": "create", "title": "Call\nBook"}]}') == [{"do": "create", "title": "Call\nBook"}]


def test_unknown_keys_and_empty_ones_are_left_out():
    written = {**FIRST, "project": "Finance", "status": "", "due": None, "labels": [], "id": {"x": [1]}}
    assert steps(json.dumps({"steps": [written]})) == [FIRST]


def test_signs_inside_a_text():
    step = {**FIRST, "title": 'Say "hi" \\ {to} [all], "steps": [', "labels": ["}", "]"]}
    assert steps(json.dumps({"steps": [step, SECOND]})) == [step, SECOND]
