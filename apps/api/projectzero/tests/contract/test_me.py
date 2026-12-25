# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from django.test import Client

from projectzero.org import changes, departments
from projectzero.tests.give import ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com")


@pytest.fixture
def me(sara):
    """What Sara's screens are told."""
    client = Client()
    client.force_login(sara)
    return lambda: client.get("/api/pz/me/").json()


@pytest.fixture
def department(sara):
    """`department("IT", sara)`: with these people in it."""

    def make(code, *members):
        with changes.change(sara, "test") as ch:
            made = departments.create(ch, name_en=code, code=code)
            for member in members:
                departments.join(ch, made, member)
        return made

    return make


def test_an_org_admin(me, sara):
    give(sara, "admin", ORG)
    answer = me()
    assert answer["settings_pages"] == [
        "setup-guide",
        "departments",
        "roles",
        "statuses",
        "labels",
        "sign-in",
        "email",
        "ai",
        "connected-apps",
        "automations",
        "api",
        "audit-log",
        "emergency-access",
        "server",
        "jobs",
    ]
    assert answer["general_editable"] and answer["members_manage"]
    assert "org.settings.manage" in answer["permissions"]["organization"]
    assert answer["permissions"]["departments"] == answer["permissions"]["projects"] == {}


def test_a_department_manager(me, sara, department):
    it, _ = department("IT"), department("HR")
    give(sara, "manager", {"department": it.id})
    answer = me()
    assert answer["settings_pages"] == ["departments"]
    assert not answer["general_editable"] and not answer["members_manage"]
    assert list(answer["permissions"]["departments"]) == [str(it.id)]
    assert answer["departments"] == [{"id": str(it.id), "code": "IT", "name": {"en": "IT", "ar": "", "label": "IT"}}]


def test_structure_only_opens_the_departments_section(me, sara, department):
    it = department("IT")
    give(sara, ["dept.structure.manage"], {"department": it.id})
    assert me()["settings_pages"] == ["departments"]


def test_general_settings_include_the_guide_statuses_and_labels(me, sara):
    give(sara, ["org.settings.manage"], ORG)
    assert me()["settings_pages"] == ["setup-guide", "statuses", "labels", "automations", "server"]


@pytest.mark.parametrize(
    "permission,page",
    [
        ("org.meetings.manage", "connected-apps"),
        ("org.emergency.use", "emergency-access"),
        ("org.tokens.manage", "api"),
        ("org.service_accounts.manage", "api"),
    ],
)
def test_one_permission_opens_its_page(me, sara, permission, page):
    give(sara, [permission], ORG)
    assert me()["settings_pages"] == [page]


def test_a_member(me, sara, department, workspace):
    department("IT", sara)
    department("HR")
    mine, _ = (
        Project.objects.create(name=name, identifier=name, workspace=workspace, network=0) for name in ("MINE", "OTHER")
    )
    give(sara, "reader", {"project": mine.id})
    answer = me()
    assert answer["settings_pages"] == []
    assert answer["permissions"]["organization"] == []
    assert answer["permissions"]["departments"] == {}
    assert list(answer["permissions"]["projects"]) == [str(mine.id)]
    assert "project.read" in answer["permissions"]["projects"][str(mine.id)]
    assert [each["code"] for each in answer["departments"]] == ["IT"]


def test_nobody_else(client):
    assert client.get("/api/pz/me/").status_code == 401
