# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json
from datetime import date

import pytest

from projectzero.ai.assistant import find
from projectzero.core.errors import Invalid

pytestmark = [pytest.mark.unit, pytest.mark.feature("ai_tasks", "assistant")]


def _read(*rows, join="and", place=True, today=date(2027, 1, 3)):
    answer = {"join": join, "conditions": [{"property": k, "op": op, "value": v} for k, op, v in rows]}
    return find.read(json.dumps(answer), find.BUILTINS, place, today, "")


@pytest.mark.parametrize(("day", "expected"), [(3, "2027-01-11"), (4, "2027-01-11")])
def test_next_monday_uses_the_following_sunday_based_week(day, expected):
    assert _read(("due date", "is", "next Monday"), today=date(2027, 1, day)) == ({"target_date__exact": expected}, [])


def test_across_projects_an_or_cannot_widen_your_work():
    tree, unread = _read(("priority", "is", "high"), ("priority", "is", "urgent"), join="or", place=None)
    assert tree == {"and": [{"assignee_id__in": "@me"}, {"or": [{"priority__in": "high"}, {"priority__in": "urgent"}]}]}
    assert unread == []


def test_unreadable_value_and_unsent_property_are_named_without_guessing():
    tree, unread = _read(("created", "is", "next week"), ("priority", "is", "low"), ("state_id__in", "is", "bad"))
    assert (tree, unread) == ({"priority__in": "low"}, ["next week", "state_id__in"])


@pytest.mark.parametrize("value", ["overdue", "today", "next Monday"])
def test_negated_dates_are_never_shown_as_positive_conditions(value):
    assert _read(("due date", "is not", value), ("priority", "is", "low")) == ({"priority__in": "low"}, [value])
    with pytest.raises(Invalid, match="not_a_filter"):
        _read(("due date", "is not", value))


def test_ambiguous_and_over_budget_field_names_are_left_out():
    fields = [(("Budget", ""), ("first", "number", [])), (("budget", "السعر"), ("second", "money", []))]
    assert find._properties(fields, 0) == find.BUILTINS
    assert find._properties(fields, 1000) == find.BUILTINS | {"السعر": ("second", "money", [])}


@pytest.mark.parametrize("answer", ["broken", "null", "[]", "{}", '{"join":"and","conditions":[{}]}'])
def test_a_broken_answer_never_turns_into_an_unfiltered_list(answer):
    with pytest.raises(Invalid, match="not_a_filter"):
        find.read(answer, find.BUILTINS, None, date.today(), "")
