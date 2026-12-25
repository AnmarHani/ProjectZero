# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import ast
import uuid
from pathlib import Path

import pytest

from projectzero.auto import registry, rules

pytestmark = [pytest.mark.unit, pytest.mark.feature("automations")]


def test_automation_has_no_dependency_on_request_decisions():
    for path in Path(registry.__file__).parent.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("projectzero.req"), path.name
                if node.module == "projectzero":
                    assert all(alias.name != "req" for alias in node.names), path.name
            if isinstance(node, ast.Import):
                assert all(not alias.name.startswith("projectzero.req") for alias in node.names), path.name


@pytest.mark.parametrize("register", [registry.register_trigger, registry.register_action])
@pytest.mark.parametrize("kind", ["approve_step", "reject_request", "skip_approval"])
def test_forbidden_kind_cannot_register(register, kind):
    with pytest.raises(ValueError):
        register(kind, {"project"}, lambda *_: None)


@pytest.mark.parametrize(
    "actions",
    [
        [],
        [{"kind": "comment", "text": "ok"}] * 11,
        [{"kind": "comment", "text": "x" * 2001}],
        [{"kind": "comment", "text": "ok", "admin": True}],
        [{"kind": "notify", "to": ["creator"], "text": "x" * 501}],
        [{"kind": "http"}],
        [{"kind": "approve"}],
        [{"kind": "set_field", "key": "priority", "value": "very high"}],
        [{"kind": "set_field", "key": "target_date", "value": {"relative": "yesterday"}}],
        [{"kind": "assign", "user_ids": [], "mode": "replace"}],
        [{"kind": []}],
        [None],
    ],
)
def test_bad_actions(actions):
    with pytest.raises(registry.Bad):
        rules.check(
            {"place": {"project": uuid.uuid4()}, "trigger": {"kind": "created"}, "actions": actions}, uuid.uuid4()
        )


@pytest.mark.parametrize(
    "hour,days,valid", [(0, -30, True), (23, 30, True), (24, 0, False), (True, 0, False), (4, 31, False)]
)
def test_date_trigger(hour, days, valid):
    rule = {
        "place": {"project": uuid.uuid4()},
        "trigger": {"kind": "date_reached", "key": "start_date", "hour": hour, "days": days},
        "actions": [{"kind": "comment", "text": "Reminder"}],
    }
    if valid:
        rules.check(rule, uuid.uuid4())
    else:
        with pytest.raises(registry.Bad):
            rules.check(rule, uuid.uuid4())
