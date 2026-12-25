# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.core.permissions import (
    BUILTIN_ROLES,
    CATALOGUE,
    DEPARTMENT,
    FOLDER,
    KINDS,
    ORGANIZATION,
    PROJECT,
    TYPE,
    tier_of,
)

pytestmark = [pytest.mark.unit, pytest.mark.feature("access")]


def test_every_permission_acts_on_some_kinds_of_place():
    """Design 6.5: what a key's name begins with says where it acts first."""
    first = {"org": ORGANIZATION, "dept": DEPARTMENT, "type": TYPE, "project": PROJECT}
    assert len(CATALOGUE) == 47
    for key, permission in CATALOGUE.items():
        assert permission.acts_on and permission.acts_on <= set(KINDS)
        assert first[key.split(".")[0]] in permission.acts_on or key.startswith("dept.requests.")
    assert {key for key, permission in CATALOGUE.items() if FOLDER in permission.acts_on} == {
        "dept.structure.manage",
        "dept.types.manage",
        "dept.access.grant",
    }
    assert {key for key, permission in CATALOGUE.items() if permission.direct} == {"type.requests.read"}


def test_only_five_project_permissions_need_a_plane_level():
    assert {key: permission.tier for key, permission in CATALOGUE.items() if permission.tier} == {
        "project.read": 5,
        "project.items.write": 15,
        "project.manage": 20,
        "project.delete": 20,
        "project.access.grant": 20,
    }


def test_the_level_of_a_role_follows_from_its_keys():
    assert tier_of({"org.audit.read", "dept.access.grant"}) is None
    assert tier_of({"project.money.read"}) == 5
    assert tier_of({"project.read", "project.items.write"}) == 15
    assert tier_of({"project.delete"}) == 20


def test_eight_built_in_roles_with_their_levels():
    assert {name: role.tier for name, role in BUILTIN_ROLES.items()} == {
        "requester": None,
        "reader": 5,
        "editor": 15,
        "resolver": None,
        "maintainer": 20,
        "manager": 20,
        "admin": None,
        "owner": None,
    }


def test_a_manager_holds_everything_of_departments_and_projects_but_sending_requests():
    keys = {key for key in CATALOGUE if key.split(".")[0] in ("dept", "project")} | {"type.requests.read"}
    assert BUILTIN_ROLES["manager"].keys == keys


@pytest.mark.feature("access")
def test_admins_hold_no_permission_inside_departments_or_projects():
    assert BUILTIN_ROLES["owner"].keys == {key for key in CATALOGUE if key.startswith("org.")}
    assert BUILTIN_ROLES["admin"].keys == BUILTIN_ROLES["owner"].keys - {"org.admins.manage"}
