# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Compare the assistant's answers with and without each invisible project, including prompt bodies and counts."""

from functools import partial

import pytest

from projectzero.tests.canary.allow import ALLOW
from projectzero.tests.canary.assistant_checks import capture
from projectzero.tests.canary.test_totals import _remove_project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]


def stable(result):
    events, bodies = result
    if isinstance(events, dict):
        return result
    kept = []
    for name, fields in events:
        if name == "waiting":
            continue
        generated = {"plan": {"id", "expires_at"}, "step": {"signed"}, "done": {"seconds"}}
        kept.append((name, {k: v for k, v in fields.items() if k not in generated.get(name, set())}))
    return kept, bodies


def _without(person, client, canary, *, side):
    _remove_project(getattr(canary, f"project_{side}").id)
    return capture(person, client, canary)


@pytest.mark.parametrize("side", ["a", "b"])
def test_no_assistant_answer_counts_hidden_project_content(side, per_person, assistant_answers):
    denied = set(assistant_answers) - ALLOW[f"item_{side}"]
    without = per_person(partial(_without, side=side), people=denied)
    assert set(without) == denied
    for person in sorted(denied):
        expected = assistant_answers[person]
        assert set(without[person]) == set(expected)
        for name, result in expected.items():
            assert stable(result) == stable(without[person][name]), (person, side, name)


def test_a_closed_item_and_missing_item_are_indistinguishable(assistant_answers):
    for person in set(assistant_answers) - ALLOW["item_b"]:
        replies = assistant_answers[person]
        assert stable(replies["change-b"]) == stable(replies["missing-work-ref"]), person
