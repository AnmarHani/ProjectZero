# SPDX-License-Identifier: AGPL-3.0-only

"""When a question or a step applies. `tests/conditions.json` is read by the tests of the web app too."""

import json
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from projectzero.core.models import OrgSettings
from projectzero.req import conditions

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("request_types")]

SHARED = json.loads((Path(__file__).parent.parent / "conditions.json").read_text())


@pytest.fixture
def today():
    given = SHARED["calendar"]
    OrgSettings.objects.update_or_create(
        defaults={"timezone": given["timezone"], "week_starts": given["week_starts"]}, pk=OrgSettings.get().pk
    )
    noon = datetime.fromisoformat(given["today"] + "T09:00:00+00:00")
    with patch("django.utils.timezone.now", return_value=noon):
        yield noon.date()


def question(key, only_when=None):
    asked = SHARED["questions"][key]
    # The ID of an option is not its key.
    options = [{"key": one, "id": f"id-{one}"} for one in asked.get("options", ())]
    return {**asked, "key": key, "field_id": key, "options": options, "only_when": only_when}


def with_ids(answers):
    def id_of(key, value):
        if "options" not in SHARED["questions"].get(key, {}):
            return value
        return [f"id-{one}" for one in value] if isinstance(value, list) else f"id-{value}"

    return {key: id_of(key, value) for key, value in answers.items()}


@pytest.mark.parametrize(
    ("tree", "answers", "expected"), [pytest.param(*case, id=about) for about, *case in SHARED["holds"]]
)
def test_holds(today, tree, answers, expected):
    form = {"sections": [{"questions": [question(key) for key in SHARED["questions"]]}]}
    known = {key: set(value) for key, value in answers.items() if key.startswith("@")}
    _, answered = conditions.asked(form, with_ids(answers), known)
    assert conditions.holds(tree, answered) is expected


@pytest.mark.parametrize(
    ("sections", "answers", "expected"), [pytest.param(*case, id=about) for about, *case in SHARED["asked"]]
)
def test_asked(today, sections, answers, expected):
    form = {"sections": [{**one, "questions": [question(*each) for each in one["questions"]]} for one in sections]}
    questions, _ = conditions.asked(form, with_ids(answers))
    assert [one["key"] for one in questions] == expected


ABOVE, LAPTOP = {"price__gt": "1500"}, {"kind__in": "laptop"}


@pytest.mark.parametrize(
    ("tree", "answers", "expected"),
    [
        (ABOVE, {"price": 5}, [{"not": ABOVE}]),
        (ABOVE, {}, [{"price__isnull": True}]),
        ({"not": LAPTOP}, {"kind": {"laptop"}}, [LAPTOP]),
        ({"ticked__exact": True}, {}, [{"not": {"ticked__exact": True}}]),
        # One is enough to break "all of".
        ({"and": [ABOVE, LAPTOP]}, {"price": 5, "kind": {"phone"}}, [{"not": ABOVE}]),
        ({"or": [ABOVE, LAPTOP]}, {"price": 5, "kind": {"phone"}}, [{"not": ABOVE}, {"not": LAPTOP}]),
        ({"or": [ABOVE, {"price__lt": "5"}]}, {}, [{"price__isnull": True}]),
        ({"not": {"or": [ABOVE, LAPTOP]}}, {"kind": {"laptop"}}, [LAPTOP]),
    ],
)
def test_why_it_is_not_met(tree, answers, expected):
    from decimal import Decimal

    answers = {key: Decimal(value) if isinstance(value, int) else value for key, value in answers.items()}
    assert not conditions.holds(tree, answers)
    found = conditions.why(tree, answers)
    assert found == expected
    assert all(conditions.holds(reason, answers) for reason in found)


@pytest.mark.parametrize(
    ("tree", "is_sound"),
    [
        (ABOVE, True),
        ({"and": [ABOVE, {"or": [LAPTOP, {"and": [{"not": LAPTOP}]}]}]}, True),
        ({"and": [{"or": [{"and": [{"or": [ABOVE]}]}]}]}, False),
        ({"and": []}, False),
        ({}, False),
        ([ABOVE], False),
        ({**ABOVE, **LAPTOP}, False),
        ({"not": {"not": ABOVE}}, False),
        ({"AND": [ABOVE]}, False),
        ({"price": "5"}, False),
        ({"__gt": "5"}, False),
        ({"price__gt": 5}, False),
        ({"price__gt": None}, False),
        ({"kind__in": ["laptop"]}, False),
        ({"name__icontains": "x" * 4001}, False),
        ({"and": [ABOVE] * 100}, True),
        ({"and": [ABOVE] * 101}, False),
        ({"and": [{"or": [ABOVE] * 60}, {"or": [ABOVE] * 60}]}, False),
    ],
)
def test_what_a_draft_can_keep(tree, is_sound):
    assert conditions.is_sound(tree) is is_sound


@pytest.mark.parametrize(
    ("tree", "fits"),
    [
        *(({f"{key}__isnull": True}, key != "ticked") for key in SHARED["questions"]),
        ({"price__gt": "1500"}, True),
        ({"price__gt": "a lot"}, False),
        ({"price__gt": True}, False),
        ({"price__icontains": "5"}, False),
        ({"price__range": "5,10"}, True),
        ({"price__range": "5"}, False),
        ({"price__range": "5,"}, False),
        ({"kind__in": "laptop,other"}, True),
        ({"kind__in": "laptop,tablet"}, False),
        ({"kind__exact": "laptop"}, False),
        ({"day__relative": "past:7:d"}, True),
        ({"day__relative": "soon"}, False),
        ({"day__gte": "2026-02-30"}, False),
        ({"moment__lte": "2026-02-28"}, True),
        ({"ticked__exact": False}, True),
        ({"ticked__exact": "false"}, False),
        ({"plan__in": "x"}, False),
        ({"notes__exact": "x"}, False),
        ({"@department__in": "5d6f3c0a-0000-4000-8000-000000000003"}, True),
        ({"@department__gt": "5"}, False),
    ],
)
def test_whether_a_question_can_be_asked_this(tree, fits):
    last = {**question("name", tree), "key": "last"}
    questions = [question(key) for key in SHARED["questions"]]
    draft = {"form": {"sections": [{"key": "s", "questions": [*questions, last]}]}, "chain": {"steps": []}}
    [(name, _)] = tree.items()
    expected = [] if fits else [{"code": "operand_type_changed", "operand": name.rpartition("__")[0], "key": "last"}]
    assert list(conditions.problems(draft)) == expected


def test_what_the_browser_is_told():
    known = {conditions.DEPARTMENT: {"d1"}}
    questions = [{"key": "team", "type": "department"}, {"key": "kind", "type": "dropdown"}]
    tree = {
        "and": [
            {"@department__in": "d1,d9"},
            {"not": {"@department__in": "d9"}},
            {"or": [{"@department__in": "d9"}, {"team__in": "d2,d9"}, {"kind__in": "laptop"}]},
        ]
    }
    assert conditions.for_browser(tree, questions, known, {"d2"}) == {
        "and": [{"and": []}, {"not": {"or": []}}, {"or": [{"or": []}, {"team__in": "d2"}, {"kind__in": "laptop"}]}]
    }


def test_the_priority_is_no_question():
    """Whoever works on the request sets it, when all steps are over: a step for urgent ones would never ask anybody."""
    steps = [{"key": "finance", "only_when": {"@priority__in": "urgent"}}]
    draft = {"form": {"sections": []}, "chain": {"steps": steps}}
    assert list(conditions.problems(draft)) == [{"code": "operand_gone", "operand": "@priority", "key": "finance"}]
