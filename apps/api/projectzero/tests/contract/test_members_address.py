# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, departments, projector, teams
from projectzero.org.gate.disabled import DISABLED
from projectzero.org.models import Department, Team
from projectzero.tests.give import ORG, give
from plane.celery import app
from plane.db.models import Project, WorkspaceMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

URL = "/api/workspaces/northwind/members/"


@pytest.fixture(autouse=True)
def installed(monkeypatch, workspace):
    monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)


class Caller:
    def __init__(self, user):
        self.user, self.client = user, Client()
        self.client.force_login(user)

    def __call__(self, method, url=URL, body=None):
        return self.client.generic(method, url, json.dumps(body or {}), content_type="application/json")

    def people(self, query=""):
        """{name: row}"""
        response = self("GET", URL + query)
        assert response.status_code == 200, response.content
        return {row["member"]["display_name"]: row for row in response.json()}


@pytest.fixture
def person(make_user):
    def make(name, *given):
        """`given` is a role and a place."""
        user = make_user(f"{name}@example.com", display_name=name)
        give(user, *(given or ([], ORG)))
        return Caller(user)

    return make


@pytest.fixture
def admin(person):
    return person("huda", "admin", ORG)


@pytest.fixture
def web(workspace):
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


@pytest.fixture
def it(db):
    with changes.automatic():
        return Department.objects.create(code="IT", name_en="IT support")


@pytest.fixture
def hr(db):
    with changes.automatic():
        return Department.objects.create(code="HR", name_en="Human resources")


@pytest.fixture
def sara(person, admin, it, hr, web):
    """In two departments and a team, with roles of her own and through a department."""
    sara = person("sara", "reader", {"project": web.id})
    with changes.automatic():
        unit = Team.objects.create(name_en="Approvers")
    with changes.change(admin.user, "test") as ch:
        departments.add_member(ch, it, sara.user)
        departments.add_member(ch, hr, sara.user)
        teams.add_member(ch, unit, sara.user)
    give([{"kind": "department", "id": it.id}], "resolver", {"department": it.id})
    return sara


def address(caller):
    return f"{URL}{WorkspaceMember.objects.get(member=caller.user).id}/"


class TestList:
    def test_has_planes_shape_and_ours(self, admin, sara, it, hr):
        admin("PATCH", address(sara), {"pz": {"manager": str(admin.user.id)}, "reason": "test"})
        sara.user.refresh_from_db()
        row = admin.people()["sara"]
        assert row.keys() == {"id", "member", "role", "is_active", "created_at", "pz"}
        assert (row["role"], row["member"]["email"]) == (15, "sara@example.com")
        assert row["pz"] == {
            "manager": {"id": str(admin.user.id), "display_name": "huda"},
            "departments": [
                {"id": str(hr.id), "code": "HR", "label": "Human resources"},
                {"id": str(it.id), "code": "IT", "label": "IT support"},
            ],
            "teams": [{"id": str(Team.objects.get().id), "label": "Approvers"}],
            # An org admin does not learn here which project it is.
            "roles": [
                {"label": "Resolver", "place_kind": "department", "place_label": "IT support"},
                {"label": "Reader", "place_kind": "project", "place_label": None},
            ],
            "last_seen": None,
            "deactivated_at": None,
            "is_owner": False,
        }

    def test_says_when_somebody_last_signed_in(self, admin, sara):
        signed_in = sara.user.date_joined
        type(sara.user).objects.filter(id=sara.user.id).update(last_login_time=signed_in)
        assert admin.people()["sara"]["pz"]["last_seen"] == signed_in.isoformat().replace("+00:00", "Z")

    def test_a_role_is_listed_once(self, admin, person, web):
        omar = person("omar", "reader", {"project": web.id})
        give(omar.user, "reader", {"project": web.id})
        give([{"kind": "everyone"}], "reader", {"project": web.id})
        # Everyone includes the admin, so now they know the project too. What everyone has is not listed.
        assert admin.people()["omar"]["pz"]["roles"] == [
            {"label": "Reader", "place_kind": "project", "place_label": "Website"}
        ]
        assert admin.people()["huda"]["pz"]["roles"] == [
            {"label": "Admin", "place_kind": "organization", "place_label": "The whole organization"}
        ]

    @pytest.mark.feature("access")
    def test_everybody_reads_who_manages_whom_and_no_more(self, admin, sara, person):
        admin("PATCH", address(sara), {"pz": {"manager": str(admin.user.id)}, "reason": "test"})
        omar = person("omar")
        for caller in (omar, sara):
            response = caller("GET")
            assert {row["member"]["display_name"] for row in response.json()} == {"huda", "sara", "omar"}
            assert all(row["pz"].keys() == {"manager"} for row in response.json())
            for hidden in ("Approvers", "IT support", "Human resources", "Reader", "Resolver", "Admin"):
                assert hidden not in response.content.decode()
        assert omar.people()["sara"]["pz"]["manager"]["display_name"] == "huda"

    @pytest.mark.feature("departments")
    def test_the_manager_of_a_department_reads_more_about_its_members(self, admin, sara, person, it, hr, web):
        """And not what else they do elsewhere: neither the other department nor the project are theirs to know."""
        lina, noor = person("lina"), person("noor", "manager", {"department": it.id})
        with changes.change(admin.user, "test") as ch:
            departments.add_member(ch, hr, lina.user)
        rows = noor.people()
        assert rows["lina"]["pz"].keys() == rows["huda"]["pz"].keys() == {"manager"}
        assert rows["sara"]["pz"] == {
            "manager": None,
            "departments": [{"id": str(it.id), "code": "IT", "label": "IT support"}],
            "teams": [{"id": str(Team.objects.get().id), "label": "Approvers"}],
            "roles": [{"label": "Resolver", "place_kind": "department", "place_label": "IT support"}],
            "last_seen": None,
        }

    @pytest.mark.feature("people")
    def test_who_left_is_shown_only_when_asked(self, admin, sara, person):
        omar = person("omar")
        sara.user.is_active = False
        sara.user.save()
        assert "sara" not in admin.people(), "before the projector has run"
        projector.project([sara.user.id])
        for caller, query in ((admin, ""), (omar, ""), (omar, "?include_inactive=1")):
            assert "sara" not in caller.people(query)
        row = admin.people("?include_inactive=1")["sara"]
        assert row["is_active"] is False and "deactivated_at" in row["pz"]

    def test_takes_as_many_queries_for_many_people(self, admin, sara, person, it):
        with CaptureQueriesContext(connection) as few:
            admin.people()
        with changes.change(admin.user, "test") as ch:
            for n in range(5):
                departments.add_member(ch, it, person(f"p{n}", "reader", {"department": it.id}).user)
        with CaptureQueriesContext(connection) as many:
            admin.people()
        assert len(many) <= len(few)


class TestChange:
    @pytest.mark.feature("people")
    def test_sets_the_manager(self, admin, sara, person):
        omar = person("omar")
        response = admin("PATCH", address(sara), {"pz": {"manager": str(omar.user.id)}})
        assert response.status_code == 200
        assert response.json() == admin.people()["sara"]
        assert response.json()["pz"]["manager"] == {"id": str(omar.user.id), "display_name": "omar"}
        entry = AuditEntry.objects.get(action="person.manager_changed")
        assert (entry.actor_id, entry.target_id) == (admin.user.id, str(sara.user.id))

        loop = admin("PATCH", address(omar), {"pz": {"manager": str(sara.user.id)}})
        assert (loop.status_code, loop.json()["code"]) == (409, "manager_loop")
        assert admin("PATCH", address(sara), {"pz": {"manager": None}}).json()["pz"]["manager"] is None

    @pytest.mark.feature("access")
    def test_who_makes_themselves_the_manager_says_why(self, admin, sara):
        body = {"pz": {"manager": str(admin.user.id)}}
        assert admin("PATCH", address(sara), body).json()["code"] == "reason_required"
        assert admin("PATCH", address(sara), body | {"reason": "I lead the team"}).status_code == 200

    @pytest.mark.feature("access")
    def test_nobody_becomes_a_workspace_admin(self, admin, sara):
        for body in ({"role": 20}, {"role": 5}, {"role": 20, "pz": {}}, {"role": 20, "is_active": False}):
            response = admin("PATCH", address(sara), body)
            assert (response.status_code, response.json()["role"]) == (200, 15)
        row = WorkspaceMember.objects.get(member=sara.user)
        assert (row.role, row.is_active) == (15, True)
        assert not AuditEntry.objects.filter(target_id=sara.user.id, action="person.manager_changed").exists()

    def test_needs_the_permission(self, admin, sara, person, it):
        noor = person("noor", "manager", {"department": it.id})
        for caller in (sara, noor):
            for method in ("PATCH", "DELETE"):
                response = caller(method, address(sara), {"pz": {"manager": None}})
                assert (response.status_code, response.json()["code"]) == (403, "forbidden")

    def test_nobody_is_removed(self, admin, sara):
        response = admin("DELETE", address(sara))
        assert (response.status_code, response.json()["code"]) == (409, "use_deactivate")
        assert WorkspaceMember.objects.get(member=sara.user).is_active

    def test_what_is_not_there(self, admin, sara):
        gone = f"{URL}{uuid.uuid4()}/"
        assert admin("PATCH", gone).status_code == admin("DELETE", gone).status_code == 404
        wrong = admin("PATCH", address(sara), {"pz": {"manager": str(uuid.uuid4())}})
        assert (wrong.status_code, wrong.json()["details"]) == (
            422,
            {"fields": {"pz": {"manager": ["does_not_exist"]}}},
        )

    def test_planes_other_methods_are_closed(self, admin, sara):
        assert admin("GET", address(sara)).status_code == 404
        assert admin("POST", f"{URL}leave/").status_code == 404
        assert "api/workspaces/<str:slug>/members/leave/" in {route for routes in DISABLED.values() for route in routes}
