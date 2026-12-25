# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811

import uuid

import pytest

from projectzero.tests.contract.test_assistant_change import confirmed, propose  # noqa: F401
from projectzero.tests.contract.test_assistant_run import confirm, new_item, signed, states
from projectzero.tests.office import of, office, told  # noqa: F401
from plane.db.models import Issue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]


def test_new_plan_from_signed_actions_only(propose, office, fake_ai):
    plan = uuid.uuid4()
    original = signed(office.sara, plan, *[new_item(office.web, f"Task {n}", description="SECRET") for n in range(5)])
    tokens = [step["signed"] for step in original]
    text = "and put the first two in progress"
    propose(text, user=office.lina, plan=tokens, status=404)
    assert not fake_ai.requests
    events = propose(text, model="follow", plan=tokens)
    assert of("plan", events)[0]["id"] != str(plan)
    assert "SECRET" not in told(fake_ai)[1] and str(office.web.id) not in told(fake_ai)[1]
    steps = of("step", events)
    assert [step["fields"].get("state_id") for step in steps] == [str(office.web.states["started"].id)] * 2 + [None] * 3
    assert not Issue.objects.exists()
    next_events = propose(
        "Drop the third and add a reminder",
        plan=[step["signed"] for step in steps],
        says={"drop": [3, 42], "add": [{"do": "create", "title": "Reminder"}]},
    )
    assert [step["fields"]["title"] for step in of("step", next_events)] == [
        "Task 0",
        "Task 1",
        "Task 3",
        "Task 4",
        "Reminder",
    ]
    assert states(confirm(office.sara, confirmed(next_events))) == [(n, "done", None) for n in range(1, 6)]
    propose(text, plan=[step["signed"] for step in of("step", next_events)], status=404)


def test_new_item_can_have_a_parent_in_same_plan(office, propose):
    events = propose(
        "Create a launch task with a child called Invite",
        where={"project": str(office.web.id)},
        says=[{"do": "create", "title": "Launch"}, {"do": "create", "title": "Invite", "under": "s1"}],
    )
    first, second = of("step", events)
    assert second["after"] == [first["n"]] and second["fields"]["parent"] == "s1"
    assert states(confirm(office.sara, confirmed(events))) == [(1, "done", None), (2, "done", None)]
    assert Issue.objects.get(name="Invite").parent.name == "Launch"
