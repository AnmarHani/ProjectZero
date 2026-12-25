# SPDX-License-Identifier: AGPL-3.0-only

import json
from threading import Thread

import pytest
from django.db import connection
from django.test import Client

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Conflict
from projectzero.org import access, changes, departments, grants, roles, teams
from projectzero.org.access import managers
from projectzero.org.models import Department, Grant, Role, Team
from projectzero.tests.give import EVERYONE, ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

# A project manager who may not see money.
NO_MONEY = ["project.read", "project.items.write", "project.manage", "project.access.grant", "project.time.log"]


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com", display_name="Sara")


@pytest.fixture
def omar(make_user):
    return make_user("omar@example.com", display_name="Omar")


@pytest.fixture
def call(omar):
    """Omar calls an address."""
    client = Client()
    client.force_login(omar)

    def send(method, path, body=None):
        return client.generic(method, f"/api/pz/{path}", json.dumps(body or {}), "application/json")

    return send


@pytest.fixture
def web(workspace):
    made = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    return {"project": str(made.id)}


@pytest.fixture
def it(workspace):
    with changes.automatic():
        return Department.objects.create(code="IT", name_en="IT")


@pytest.fixture
def team():
    with changes.automatic():
        return Team.objects.create(name_en="Design")


def in_team(team):
    return [{"kind": "team", "id": team.id}]


def person(user):
    return [{"kind": "person", "id": str(user.id)}]


def refusal(response):
    return response.status_code, response.json()["code"]


class TestGrant:
    def test_never_gives_more_than_the_person_holds_there(self, call, omar, sara, web):
        give(omar, NO_MONEY, web)
        with changes.automatic():
            role = Role.objects.create(name_en="Accountant", tier=5, permissions=["project.read", "project.money.read"])
        body = {"role": str(role.id), "audience": person(sara), "place": web}
        response = call("POST", "grants/", body)
        assert refusal(response) == (403, "cannot_grant_more_than_you_hold")
        assert response.json()["details"] == {"permissions": ["project.money.read"]}
        assert response.json()["message"].startswith("This role allows more than you may do here")
        assert access.permissions(sara.id, web) == set()

        assert call("POST", "grants/", body | {"role": str(roles.builtin("editor").id)}).status_code == 201
        give(omar, ["project.money.read"], web)
        assert call("POST", "grants/", body).status_code == 201

    def test_is_not_helped_by_what_they_hold_elsewhere(self, call, omar, sara, web, workspace):
        other = Project.objects.create(name="App", identifier="APP", workspace=workspace, network=0)
        give(omar, NO_MONEY, web)
        give(omar, "manager", {"project": other.id})
        body = {"role": str(roles.builtin("manager").id), "audience": person(sara), "place": web}
        assert refusal(call("POST", "grants/", body)) == (403, "cannot_grant_more_than_you_hold")

    @pytest.mark.feature("access")
    def test_of_an_org_admin_gives_anything_and_to_themselves_with_a_reason(self, call, omar, sara, web):
        give(omar, "admin", ORG)
        body = {"role": str(roles.builtin("manager").id), "place": web}
        assert call("POST", "grants/", body | {"audience": person(sara)}).status_code == 201
        mine = body | {"audience": person(omar)}
        response = call("POST", "grants/", mine)
        assert refusal(response) == (422, "reason_required")
        assert response.json()["message"].startswith("This gives you more access than you have now")
        [line] = response.json()["details"]["grows"]
        assert (line["kind"], line["place"], line["label"]) == ("permissions", web, None)
        assert "project.manage" in line["permissions"]
        assert "Website" not in response.content.decode()
        assert call("POST", "grants/", mine | {"reason": "Handover"}).status_code == 201
        assert AuditEntry.objects.get(action="access.self_granted").reason == "Handover"

    def test_of_a_role_in_the_organization_is_for_named_people(self, call, omar, sara, team, it):
        give(omar, "owner", ORG)
        body = {"role": str(roles.builtin("admin").id), "place": ORG}
        for entry in (
            {"kind": "team", "id": str(team.id)},
            {"kind": "department", "id": str(it.id)},
            EVERYONE,
        ):
            for entries in ([entry], [entry, *person(sara)]):
                response = call("POST", "grants/", body | {"audience": entries})
                assert refusal(response) == (422, "admin_needs_named_people")
        assert call("POST", "grants/", body | {"audience": person(sara)}).status_code == 201


class TestMembership:
    def test_of_a_department_that_gives_more(self, call, omar, sara, web, it):
        there = {"department": it.id}
        give(omar, ["dept.members.manage"], there)
        address = f"departments/{it.id}/members/"
        assert call("POST", address, {"person": str(sara.id)}).status_code == 204
        assert call("DELETE", address, {"person": str(sara.id)}).status_code == 204

        give([{"kind": "department", "id": it.id}], "editor", web)
        response = call("POST", address, {"person": str(sara.id)})
        assert refusal(response) == (403, "confers_more_than_you_hold")
        assert response.json()["details"] == {"department": str(it.id)}
        assert web["project"] not in response.content.decode()
        assert not it.members.exists()

        give(omar, "editor", web)
        assert call("POST", address, {"person": str(sara.id)}).status_code == 204
        assert access.tier(sara.id, web["project"]) == 15

    def test_of_a_team_that_gives_more(self, call, omar, sara, web, it, team):
        give(omar, ["org.groups.manage"], ORG)
        give(in_team(team), "reader", web)
        give(in_team(team), "resolver", {"department": it.id})
        address = f"teams/{team.id}/members/"
        # Every key of the role counts, also one that does nothing in that place (Reader's `type.requests.read`).
        for role, place in (("reader", web), ("resolver", {"department": it.id})):
            for who in (sara, omar):
                assert refusal(call("POST", address, {"person": str(who.id)})) == (403, "confers_more_than_you_hold")
            give(omar, role, place)
        assert call("POST", address, {"person": str(sara.id)}).status_code == 204

    def test_changed_with_the_person(self, call, omar, sara, web, it, team):
        """`org.people.manage` alone is enough to change where a person belongs."""
        give(omar, ["org.people.manage"], ORG)
        give([{"kind": "department", "id": it.id}], "manager", {"department": it.id})
        give(in_team(team), "reader", web)
        address = f"people/{sara.id}/"
        for body, details in (
            ({"departments": [str(it.id)]}, {"department": str(it.id)}),
            ({"teams": [str(team.id)]}, {"team": str(team.id)}),
        ):
            response = call("PATCH", address, body)
            assert refusal(response) == (403, "confers_more_than_you_hold")
            assert response.json()["details"] == details
        assert access.held(sara.id) == {}
        with changes.automatic():
            team.members.create(user=sara)
        kept = call("PATCH", address, {"teams": [str(team.id)], "locale": "ar"})
        assert kept.status_code == 200, "a membership that stays is not given"

    @pytest.mark.feature("access")
    def test_of_oneself_asks_for_a_reason(self, call, omar, web, it, team):
        give(omar, "admin", ORG)
        give(in_team(team), "reader", web)
        own = f"people/{omar.id}/"
        for method, path, body, kinds in (
            ("POST", f"teams/{team.id}/members/", {"person": str(omar.id)}, ["permissions", "team"]),
            ("PATCH", own, {"teams": [str(team.id)]}, ["permissions", "team"]),
            ("PATCH", own, {"departments": [str(it.id)]}, ["department"]),
        ):
            response = call(method, path, body)
            assert refusal(response) == (422, "reason_required")
            assert [line["kind"] for line in response.json()["details"]["grows"]] == kinds
        assert access.tier(omar.id, web["project"]) == 0
        assert call("PATCH", own, {"teams": [str(team.id)], "reason": "Covering for Sara"}).status_code == 200
        assert access.tier(omar.id, web["project"]) == 5


@pytest.mark.feature("access")
class TestRole:
    @pytest.fixture
    def own(self, omar):
        """The role that lets Omar change roles."""
        return give(omar, ["org.roles.manage"], ORG).role

    def test_never_holds_more_for_the_organization_than_its_author(self, call, omar, own):
        body = {"permissions": ["org.roles.manage", "org.access.manage"]}
        changed = call("PATCH", f"roles/{own.id}/", body)
        created = call("POST", "roles/", body | {"name": {"en": "Helper"}})
        for response in (changed, created):
            assert refusal(response) == (403, "cannot_grant_more_than_you_hold")
            assert response.json()["details"] == {"permissions": ["org.access.manage"]}
            assert response.json()["message"].startswith("You do not hold all of these permissions")
        assert access.permissions(omar.id, ORG) == {"org.roles.manage"}
        assert not Role.objects.filter(name_en="Helper").exists()

    def test_never_gives_more_where_somebody_has_it(self, call, omar, sara, own, web):
        address = f"roles/{give(sara, ['project.read'], web).role_id}/"
        for body in ({"permissions": ["project.money.read"]}, {"permissions": ["project.items.write"]}):
            assert refusal(call("PATCH", address, body)) == (403, "cannot_grant_more_than_you_hold")
        assert access.permissions(sara.id, web) == {"project.read"}
        assert call("PATCH", address, {"name": {"en": "Reader"}}).status_code == 200
        give(omar, "manager", web)
        raised = call("PATCH", address, {"permissions": ["project.items.write"]}).json()
        assert (raised["permissions"], raised["tier"]) == (["project.items.write", "project.read"], 15)

    @pytest.mark.feature("access")
    def test_that_gives_its_author_more_needs_a_reason(self, call, omar, web):
        give(omar, "admin", ORG)
        address = f"roles/{give(omar, ['project.read'], web).role_id}/"
        body = {"permissions": ["project.money.read"]}
        response = call("PATCH", address, body)
        assert refusal(response) == (422, "reason_required")
        [line] = response.json()["details"]["grows"]
        assert (line["permissions"], line["label"]) == (["project.money.read"], "Website")
        answer = call("PATCH", address, body | {"reason": "Year end"})
        assert answer.status_code == 200
        assert "reason" not in answer.json()
        assert AuditEntry.objects.get(action="role.changed").reason == "Year end"


@pytest.mark.feature("departments")
class TestLast:
    def test_manager_of_a_department(self, call, omar, sara, it):
        give(omar, "admin", ORG)
        there = {"department": str(it.id)}
        last = give(sara, "manager", there)
        response = call("DELETE", f"grants/{last.id}/")
        assert refusal(response) == (409, "last_manager")
        assert response.json()["details"] == there
        assert response.json()["message"].startswith("This would leave a department without a manager")
        body = {"role": str(roles.builtin("manager").id), "audience": person(omar), "place": there}
        assert call("POST", "grants/", body | {"reason": "Until we hire"}).status_code == 201
        assert call("DELETE", f"grants/{last.id}/").status_code == 204

    @pytest.mark.feature("people")
    def test_org_admin(self, call, omar, sara):
        own = give(omar, ["org.access.manage"], ORG)
        response = call("DELETE", f"grants/{own.id}/")
        assert refusal(response) == (409, "last_org_admin")
        assert response.json()["message"].startswith("This would leave the organization without an org admin")
        give(sara, "admin", ORG)
        assert call("DELETE", f"grants/{own.id}/").status_code == 204

    @pytest.mark.django_db(transaction=True)
    def test_two_managers_removed_at_once(self, omar, sara, it, team):
        """One through a grant and one through a team, in two connections."""
        give(omar, "admin", ORG)
        there = {"department": it.id}
        given = give(sara, "manager", there)
        give(in_team(team), "manager", there)
        with changes.automatic():
            team.members.create(user=omar)
        outcome = []

        def other():
            try:
                with changes.change(omar) as ch:
                    teams.remove_member(ch, team, omar)
            except Conflict as error:
                outcome.append(error.code)
            finally:
                connection.close()

        thread = Thread(target=other)
        with changes.change(omar) as ch:
            grants.revoke(ch, Grant.objects.get(id=given.id))
            thread.start()
            thread.join(0.5)
            assert thread.is_alive(), "the second change did not wait"
        thread.join(10)
        assert outcome == ["last_manager"]
        assert managers.department_managers(it.id) == {omar.id}


def test_the_limits_hold_below_the_addresses(omar, sara, it):
    """Nothing that uses the services can go around them."""
    with pytest.raises(Exception, match="confers_more_than_you_hold"), changes.change(omar) as ch:
        give([{"kind": "department", "id": it.id}], "resolver", {"department": it.id})
        departments.add_member(ch, it, sara)
    assert not it.members.exists()
