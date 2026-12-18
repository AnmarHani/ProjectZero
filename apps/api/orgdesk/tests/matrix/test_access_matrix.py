# SPDX-License-Identifier: AGPL-3.0-only

"""Permission by role by place, written out from design 6.5 and not read from the code it checks (NFR-12)."""

import re
from pathlib import Path

import pytest

from orgdesk.core.permissions import CATALOGUE
from orgdesk.org import access, changes, departments
from orgdesk.tests.give import ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-04.2"), pytest.mark.fr("NFR-12")]

CODE = Path(__file__).resolve().parents[2]

# Role -> the kind of place where it is held.
ROLES = {
    "org_admin": "organization",
    "department_manager": "department",
    "resolver": "department",
    "project_manager": "project",
    "member": "project",
    "viewer": "project",
}

# Permission -> the built-in roles that hold it in their place. All others are refused there, and everybody elsewhere.
MATRIX = {
    "org.people.manage": {"org_admin"},
    "org.groups.manage": {"org_admin"},
    "org.departments.manage": {"org_admin"},
    "org.roles.manage": {"org_admin"},
    "org.access.manage": {"org_admin"},
    "org.settings.manage": {"org_admin"},
    "org.signin.manage": {"org_admin"},
    "org.email.manage": {"org_admin"},
    "org.ai.manage": {"org_admin"},
    "org.audit.read": {"org_admin"},
    "org.overview.read": {"org_admin"},
    "org.requests.read_shared": {"org_admin"},
    "org.emergency.use": {"org_admin"},
    "org.jobs.read": {"org_admin"},
    "org.project.create": {"org_admin"},
    "org.clients.manage": {"org_admin"},
    "org.meetings.manage": {"org_admin"},
    "dept.settings.manage": {"department_manager"},
    "dept.members.manage": {"department_manager"},
    "dept.types.manage": {"department_manager"},
    "dept.access.grant": {"department_manager"},
    "dept.requests.read_all": {"department_manager"},
    "dept.requests.assign": {"department_manager"},
    "dept.requests.resolve": {"department_manager", "resolver"},
    "dept.requests.submit_for": {"department_manager"},
    "dept.requests.share": {"department_manager"},
    "project.read": {"project_manager", "member", "viewer"},
    "project.items.write": {"project_manager", "member"},
    "project.manage": {"project_manager"},
    "project.access.grant": {"project_manager"},
    "project.fields.manage": {"project_manager"},
    "project.automation.manage": {"project_manager"},
    "project.import": {"project_manager"},
    "project.baseline.manage": {"project_manager"},
    "project.reports.create": {"project_manager"},
    "project.time.log": {"project_manager", "member"},
    "project.time.manage": {"project_manager"},
    "project.money.read": {"project_manager"},
    "project.money.manage": {"project_manager"},
}

# Permissions that can be held and that no address asks for yet -> the milestone that uses them first (design 13).
PENDING = {
    "org.clients.manage": "M5",
    "dept.requests.submit_for": "M3",
    "dept.requests.share": "M3",
    "project.automation.manage": "M4",
    "project.import": "M5",
    "project.baseline.manage": "M5",
    "project.reports.create": "M5",
    "project.time.log": "M6",
    "project.time.manage": "M6",
    "project.money.read": "M6",
    "project.money.manage": "M6",
}


@pytest.fixture
def place_of(workspace, make_user):
    """`place_of["project"]` is where the roles of that kind are held, `place_of["other project"]` another one."""
    with changes.change(workspace.owner) as ch:
        it, hr = (departments.create(ch, code=code, name_en=code).id for code in ("IT", "HR"))
    web, app = (
        Project.objects.create(name=code, identifier=code, workspace=workspace, network=0).id for code in ("WEB", "APP")
    )
    return {
        "organization": ORG,
        "department": {"department": it},
        "other department": {"department": hr},
        "project": {"project": web},
        "other project": {"project": app},
    }


def test_every_permission_has_a_row():
    assert MATRIX.keys() == CATALOGUE.keys(), "Say in MATRIX which roles hold it"
    assert PENDING.keys() <= CATALOGUE.keys()
    print(f"{len(MATRIX)} permissions, {len(PENDING)} that nothing asks for yet: {', '.join(PENDING)}")


def asked_for(root=CODE):
    """The permissions that our code names outside the catalogue and the tests, by their constant or their key."""
    names = {key: re.compile(rf"\b{key.upper().replace('.', '_')}\b|[\"']{re.escape(key)}[\"']") for key in CATALOGUE}
    sources = [
        path.read_text()
        for path in root.rglob("*.py")
        if not {"tests", "migrations"} & set(path.relative_to(root).parts) and path != root / "core/permissions.py"
    ]
    return {key for key, name in names.items() if any(name.search(source) for source in sources)}


def test_pending_says_what_nothing_asks_for_yet():
    """A permission that an address checks leaves PENDING, so the matrix always says which ones are in use."""
    used = asked_for()
    assert used & PENDING.keys() == set(), "These are asked for now: remove them from PENDING"
    assert CATALOGUE.keys() - used - PENDING.keys() == set(), "Nothing asks for these: list them in PENDING"


def test_a_permission_counts_by_its_constant_or_its_key(tmp_path):
    (tmp_path / "core").mkdir()
    (tmp_path / "core/permissions.py").write_text("ORG_CLIENTS_MANAGE = 'org.clients.manage'")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_x.py").write_text("PROJECT_IMPORT")
    (tmp_path / "a.py").write_text("can(user, PROJECT_TIME_LOG, place)\nneeds('project.money.read')\nPROJECT_TIME_LOGS")
    assert asked_for(tmp_path) == {"project.time.log", "project.money.read"}


@pytest.mark.django_db
@pytest.mark.parametrize("role", ROLES)
def test_a_role_allows_its_permissions_in_its_place_and_nothing_else(make_user, place_of, role):
    """38 permissions in 5 places. Each has a role that allows it and roles and places that do not."""
    person = make_user(f"{role}@example.com")
    give(person, role, place_of[ROLES[role]])
    allowed = {
        (permission, name)
        for permission in MATRIX
        for name, place in place_of.items()
        if access.can(person.id, permission, place)
    }
    assert allowed == {(permission, ROLES[role]) for permission, roles in MATRIX.items() if role in roles}


@pytest.mark.django_db
@pytest.mark.fr("FR-04.4")
@pytest.mark.parametrize("permission", MATRIX)
def test_one_permission_is_allowed_alone_and_refused_when_it_is_the_only_one_missing(make_user, place_of, permission):
    place_type = CATALOGUE[permission].place_type
    siblings = [key for key in MATRIX if CATALOGUE[key].place_type == place_type and key != permission]
    holder, other = make_user("holder@example.com"), make_user("other@example.com")
    give(holder, [permission], place_of[place_type])
    give(other, siblings, place_of[place_type])
    assert access.permissions(holder.id, place_of[place_type]) == {permission}
    assert access.permissions(other.id, place_of[place_type]) == set(siblings)
