# SPDX-License-Identifier: AGPL-3.0-only

"""A department's settings page: who opens it, and what it shows them."""

import uuid

import pytest
from django.test import Client

from projectzero.org import changes
from projectzero.tests.desk import caller, desk  # noqa: F401
from projectzero.tests.give import ORG, give

pytestmark = [
    pytest.mark.contract,
    pytest.mark.django_db,
    pytest.mark.feature("departments"),
    pytest.mark.feature("places"),
]


@pytest.fixture
def mona(desk):  # noqa: F811
    """Manages IT."""
    return caller(desk.mona)


@pytest.fixture
def folders(desk, mona):  # noqa: F811
    """IT has the folders Support and Plans, in this order."""

    def make(name):
        made = mona("POST", f"departments/{desk.it.id}/folders/", {"name": {"en": name, "ar": ""}})
        assert made.status_code == 201, made.content
        return made.json()["id"]

    return make("Support"), make("Plans")


def test_who_runs_the_department(desk, mona, folders):  # noqa: F811
    support, plans = folders
    answer = mona("GET", f"departments/{desk.it.id}/")
    assert answer.status_code == 200, answer.content
    assert answer.json() == {
        "id": str(desk.it.id),
        "name": {"en": "IT", "ar": "تقنية المعلومات", "label": "IT"},
        "code": "IT",
        "member_count": 0,
        "can": ["members", "roles", "folders"],
        "folders": [
            {
                "id": support,
                "name": {"en": "Support", "ar": "", "label": "Support"},
            },
            {
                "id": plans,
                "name": {"en": "Plans", "ar": "", "label": "Plans"},
            },
        ],
    }


def test_who_runs_every_department(desk, folders, make_user):  # noqa: F811
    """Renames it and chooses its members. Its folders are for who runs it, as in the tree."""
    admin = make_user("huda@example.com", display_name="Huda")
    give(admin, ["org.departments.manage"], ORG)
    answer = caller(admin)("GET", f"departments/{desk.it.id}/").json()
    assert answer["can"] == ["rename", "members"]
    assert answer["folders"] == []
    assert caller(admin)("GET", f"departments/{uuid.uuid4()}/").status_code == 404


def test_who_may_not(desk, mona, make_user):  # noqa: F811
    nour = make_user("nour@example.com", display_name="Nour")
    granter = make_user("adam@example.com", display_name="Adam")
    give(granter, ["dept.access.grant"], {"department": desk.it.id})
    with changes.automatic():
        desk.it.members.create(user=nour)
    for who in (desk.omar, nour, granter):
        assert caller(who)("GET", f"departments/{desk.it.id}/").status_code == 403
    # Another department, or one that is not there, answers the same.
    assert mona("GET", f"departments/{uuid.uuid4()}/").status_code == 403
    assert mona("PATCH", f"departments/{desk.it.id}/", {"name": {"en": "IT", "ar": ""}}).status_code == 403
    assert Client().get(f"/api/pz/departments/{desk.it.id}/").status_code in (401, 403)


def test_whoever_runs_its_settings_finds_the_page(desk, make_user):  # noqa: F811
    maintainer = make_user("lina@example.com", display_name="Lina")
    give(maintainer, ["dept.settings.manage"], {"department": desk.it.id})
    assert "departments" in caller(maintainer)("GET", "me/").json()["settings_pages"]
    listed = caller(maintainer)("GET", "departments/").json()["results"]
    assert [row["code"] for row in listed] == ["IT"]
    assert caller(maintainer)("GET", f"departments/{desk.it.id}/").json()["can"] == ["folders"]


def test_structure_only(desk, make_user, folders):  # noqa: F811
    maintainer = make_user("structure@example.com", display_name="Nora")
    give(maintainer, ["dept.structure.manage"], {"department": desk.it.id})
    call = caller(maintainer)
    assert [row["code"] for row in call("GET", "departments/").json()["results"]] == ["IT"]
    path = f"departments/{desk.it.id}/"
    detail = call("GET", path).json()
    assert detail["can"] == []
    assert detail["folders"] == []
    assert call("PATCH", path, {"name": {"en": "New", "ar": ""}}).status_code == 403
