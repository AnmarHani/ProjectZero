# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Portable project data must be unambiguous before a template can be published."""

from uuid import uuid4

import pytest

from projectzero.proj.tpl import payload, project_part

pytestmark = [pytest.mark.unit, pytest.mark.feature("templates")]


@pytest.mark.parametrize("defaults", [(False, False), (True, True), ("true", False)])
def test_one_explicit_default_in_a_templates_own_states(defaults):
    source = {
        "name": "Site",
        "states": [
            {"name": "Ready", "group": "unstarted", "default": defaults[0]},
            {"name": "Started", "group": "started", "default": defaults[1]},
        ],
    }
    content = {"format": 1, "kind": "project", "project": source, "items": [{"n": 1, "title": "Test"}]}
    assert any(p.at == "project.states" and p.code == "bad_state" for p in payload.validate(content, "project"))


def test_legacy_state_name_keeps_its_group_when_the_destination_uses_other_names():
    source = {"name": "Site", "states": [{"name": "Doing", "name_ar": "العمل", "group": "started", "default": True}]}
    assert project_part.state_request(source, {"name": "العمل"}) == {"name": "العمل", "group": "started"}
    item = {"n": 1, "title": "Stop", "state": {"group": "cancelled"}}
    content = {"format": 1, "kind": "project", "project": source, "items": [item]}
    assert any(p.at == "project.states" and p.code == "bad_state" for p in payload.validate(content, "project"))


def test_field_definitions_cannot_import_permissions_or_defaults_naming_a_person():
    person = {"id": str(uuid4()), "name": {"en": "Lead", "ar": ""}, "type": "person"}
    assert project_part.valid_definitions({"fields": [person]})
    for extra in ({"default": str(uuid4())}, {"view_roles": [str(uuid4())]}, {"edit_roles": [str(uuid4())]}):
        assert not project_part.valid_definitions({"fields": [person | extra]})
    assert not project_part.valid_definitions({"fields": [person, person]})
    assert not project_part.valid_definitions({"fields": None})
