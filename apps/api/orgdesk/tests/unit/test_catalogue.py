# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from orgdesk.core.permissions import BUILTIN_ROLES, CATALOGUE, DEPARTMENT, ORGANIZATION, PROJECT

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-04.1")]


def test_every_permission_belongs_to_a_place():
    places = {"org": ORGANIZATION, "dept": DEPARTMENT, "project": PROJECT}
    assert len(CATALOGUE) == 39
    assert {key: permission.place_type for key, permission in CATALOGUE.items()} == {
        key: places[key.split(".")[0]] for key in CATALOGUE
    }


def test_only_four_project_permissions_need_a_plane_level():
    assert {key: permission.tier for key, permission in CATALOGUE.items() if permission.tier} == {
        "project.read": 5,
        "project.items.write": 15,
        "project.manage": 20,
        "project.access.grant": 20,
    }


@pytest.mark.parametrize("name", BUILTIN_ROLES)
def test_built_in_roles_hold_only_what_their_place_and_level_allow(name):
    role = BUILTIN_ROLES[name]
    assert role.keys
    for key in role.keys:
        assert CATALOGUE[key].place_type == role.place_type
        assert (CATALOGUE[key].tier or 0) <= (role.tier or 0)


def test_the_top_role_of_each_place_holds_everything_there():
    for name in ("org_admin", "department_manager", "project_manager"):
        role = BUILTIN_ROLES[name]
        assert role.keys == {key for key, permission in CATALOGUE.items() if permission.place_type == role.place_type}


@pytest.mark.fr("FR-04.7")
def test_org_admins_hold_no_permission_inside_departments_or_projects():
    assert all(key.startswith("org.") for key in BUILTIN_ROLES["org_admin"].keys)
