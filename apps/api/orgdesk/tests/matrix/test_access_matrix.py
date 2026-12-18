# SPDX-License-Identifier: AGPL-3.0-only

"""Permission by role by place, written out from design 6.1 and 6.5 and not read from the code it checks (NFR-12)."""

import re
from pathlib import Path

import pytest

from orgdesk.core.errors import Invalid
from orgdesk.core.permissions import CATALOGUE
from orgdesk.org import access, changes, departments, roles
from orgdesk.org.access import limits
from orgdesk.org.models import Folder, ProjectPlace
from orgdesk.req import types
from orgdesk.tests.desk import ICON
from orgdesk.tests.give import ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-04.2"), pytest.mark.fr("NFR-12")]

CODE = Path(__file__).resolve().parents[2]
ORG_, D, F, P, T = "organization", "department", "folder", "project", "type"
ROLES = {
    "AD": "admin",
    "MG": "manager",
    "MT": "maintainer",
    "ED": "editor",
    "RD": "reader",
    "RS": "resolver",
    "RQ": "requester",
}

# Permission -> the kinds of place where it acts, and the built-in roles that hold it.
MATRIX = {
    "org.people.manage": ({ORG_}, {"AD"}),
    "org.groups.manage": ({ORG_}, {"AD"}),
    "org.departments.manage": ({ORG_}, {"AD"}),
    "org.roles.manage": ({ORG_}, {"AD"}),
    "org.access.manage": ({ORG_}, {"AD"}),
    "org.settings.manage": ({ORG_}, {"AD"}),
    "org.signin.manage": ({ORG_}, {"AD"}),
    "org.email.manage": ({ORG_}, {"AD"}),
    "org.ai.manage": ({ORG_}, {"AD"}),
    "org.audit.read": ({ORG_}, {"AD"}),
    "org.overview.read": ({ORG_}, {"AD"}),
    "org.requests.read_shared": ({ORG_}, {"AD"}),
    "org.emergency.use": ({ORG_}, {"AD"}),
    "org.jobs.read": ({ORG_}, {"AD"}),
    "org.project.create": ({ORG_}, {"AD"}),
    "org.clients.manage": ({ORG_}, {"AD"}),
    "org.meetings.manage": ({ORG_}, {"AD"}),
    "dept.settings.manage": ({D}, {"MG"}),
    "dept.members.manage": ({D}, {"MG"}),
    "dept.structure.manage": ({D, F}, {"MG", "MT"}),
    "dept.types.manage": ({D, F, T}, {"MG"}),
    "dept.access.grant": ({D, F, T}, {"MG"}),
    "dept.requests.read_all": ({T}, {"MG"}),
    "dept.requests.assign": ({T}, {"MG"}),
    "dept.requests.resolve": ({T}, {"MG", "RS"}),
    "dept.requests.submit_for": ({T}, {"MG"}),
    "dept.requests.share": ({T}, {"MG"}),
    "type.request": ({T}, {"RQ"}),
    "type.requests.read": ({T}, {"RD", "MG"}),
    "project.read": ({P}, {"MG", "MT", "ED", "RD"}),
    "project.items.write": ({P}, {"MG", "MT", "ED"}),
    "project.manage": ({P}, {"MG", "MT"}),
    "project.delete": ({P}, {"MG"}),
    "project.access.grant": ({P}, {"MG"}),
    "project.fields.manage": ({P}, {"MG", "MT"}),
    "project.import": ({P}, {"MG", "MT"}),
    "project.baseline.manage": ({P}, {"MG", "MT"}),
    "project.reports.create": ({P}, {"MG", "MT"}),
    "project.automation.manage": ({P}, {"MG"}),
    "project.time.log": ({P}, {"MG", "MT", "ED"}),
    "project.time.manage": ({P}, {"MG"}),
    "project.money.read": ({P}, {"MG"}),
    "project.money.manage": ({P}, {"MG"}),
}
# Counts only from a grant on the place itself.
DIRECT = {"type.requests.read"}

# Where each built-in role may be given (FR-04.18): on the organization only what opens no request and manages no
# place, and elsewhere where one of its keys acts on the place or on something it may hold.
GIVEN_ON = {
    "admin": {ORG_},
    "requester": {ORG_, D, F, T},
    "reader": {ORG_, D, F, P, T},
    "editor": {ORG_, D, F, P},
    "resolver": {D, F, T},
    "maintainer": {D, F, P},
    "manager": {D, F, P, T},
}

# The places of the test: name -> kind. IT holds a folder, which holds WEB and the laptop type; APP and the phone type
# are in IT itself. HR is another department and SHARED a project of the organization.
KIND = {
    "organization": ORG_,
    "IT": D,
    "folder": F,
    "WEB": P,
    "laptop": T,
    "APP": P,
    "phone": T,
    "HR": D,
    "HR type": T,
    "SHARED": P,
}
# Name -> the place and every place in it, however deep.
UNDER = {
    "organization": set(KIND),
    "IT": {"IT", "folder", "WEB", "laptop", "APP", "phone"},
    "folder": {"folder", "WEB", "laptop"},
    "WEB": {"WEB"},
    "laptop": {"laptop"},
}
# Kind of place -> where a role of the test is given.
GIVEN_AT = {ORG_: "organization", D: "IT", F: "folder", P: "WEB", T: "laptop"}

# Permissions that can be held and that no address asks for yet -> the milestone that uses them first (design 13).
PENDING = {
    "org.clients.manage": "M5",
    "dept.requests.submit_for": "M3",
    "dept.requests.share": "M3",
    "project.automation.manage": "M4",
    "project.import": "M5",
    "project.baseline.manage": "M5",
    "project.reports.create": "M5",
    "project.money.read": "M6",
    "project.money.manage": "M6",
}


def held_at(keys, given_at):
    """What design 6.1 says that keys given at one place hold, as (key, place) pairs."""
    return {
        (key, name)
        for key in keys
        for name in UNDER[given_at]
        if KIND[name] in MATRIX[key][0] and (key not in DIRECT or name == given_at)
    }


@pytest.fixture
def place_of(workspace):
    with changes.change(workspace.owner) as ch:
        it, hr = (departments.create(ch, code=code, name_en=code) for code in ("IT", "HR"))
        folder = Folder.objects.create(department=it, name_en="Folder")
        laptop = types.create(ch, it, {"en": "Laptop", "ar": ""}, ICON, folder)
        phone = types.create(ch, it, {"en": "Phone", "ar": ""}, ICON)
        hr_type = types.create(ch, hr, {"en": "Leave", "ar": ""}, ICON)
    web, app, shared = (
        Project.objects.create(name=code, identifier=code, workspace=workspace, network=0)
        for code in ("WEB", "APP", "SHARED")
    )
    with changes.automatic():
        ProjectPlace.objects.create(project=web, department=it, folder=folder)
        ProjectPlace.objects.create(project=app, department=it)
    ids = {"IT": it.id, "HR": hr.id, "folder": folder.id, "WEB": web.id, "APP": app.id, "SHARED": shared.id}
    ids |= {"laptop": laptop.id, "phone": phone.id, "HR type": hr_type.id}
    return {"organization": ORG} | {name: {KIND[name]: id} for name, id in ids.items()}


def test_every_permission_has_a_row():
    assert MATRIX.keys() == CATALOGUE.keys(), "Say in MATRIX which roles hold it and where it acts"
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
@pytest.mark.parametrize(("role", "kind"), [(role, kind) for role, kinds in GIVEN_ON.items() for kind in sorted(kinds)])
def test_a_role_holds_its_permissions_where_it_is_given_and_below(make_user, place_of, role, kind):
    """Seven roles on each kind of place where they may be given, asked at ten places of every kind."""
    person, given_at = make_user(f"{role}.{kind}@example.com"), GIVEN_AT[kind]
    give(person, role, place_of[given_at])
    keys = {key for key, (_, holders) in MATRIX.items() if any(ROLES[holder] == role for holder in holders)}
    allowed = {
        (permission, name)
        for permission in MATRIX
        for name, place in place_of.items()
        if access.can(person.id, permission, place)
    }
    assert allowed == held_at(keys, given_at)


@pytest.mark.django_db
@pytest.mark.parametrize("role", GIVEN_ON)
def test_a_role_is_given_only_where_it_may_be(place_of, role):
    """FR-04.18: refused on another kind of place, to anybody."""
    found = set()
    for kind, name in GIVEN_AT.items():
        try:
            limits.check_place(roles.builtin(role), None, place_of[name])
            found.add(kind)
        except Invalid:
            pass
    assert found == GIVEN_ON[role]


@pytest.mark.django_db
@pytest.mark.fr("FR-04.4")
@pytest.mark.parametrize("permission", MATRIX)
def test_one_permission_is_allowed_alone_and_refused_when_it_is_the_only_one_missing(make_user, place_of, permission):
    kinds = MATRIX[permission][0]
    kind = next(kind for kind in (ORG_, D, F, P, T) if kind in kinds)
    place = place_of[GIVEN_AT[kind]]
    siblings = [key for key, (where, _) in MATRIX.items() if kind in where and key != permission]
    holder, other = make_user("holder@example.com"), make_user("other@example.com")
    give(holder, [permission], place)
    give(other, siblings, place)
    assert access.permissions(holder.id, place) == {permission}
    assert access.permissions(other.id, place) == set(siblings)


@pytest.mark.django_db
@pytest.mark.fr("FR-04.15")
def test_reading_a_department_opens_none_of_its_requests(make_user, place_of):
    """The owner's rule: Reader on a department, as its members have it by default, reads its projects and opens no
    request. Reader on the type itself does."""
    person = make_user("reader@example.com")
    give(person, "reader", place_of["IT"])
    opens = ("type.requests.read", "dept.requests.read_all", "dept.requests.resolve")
    assert not any(access.can(person.id, key, place_of[name]) for key in opens for name in ("laptop", "phone"))
    assert access.can(person.id, "project.read", place_of["WEB"])
    give(person, "reader", place_of["laptop"])
    assert access.can(person.id, "type.requests.read", place_of["laptop"])
    assert not access.can(person.id, "type.requests.read", place_of["phone"])
