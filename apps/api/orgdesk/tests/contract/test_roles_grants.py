# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.test import Client

from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.permissions import CATALOGUE
from orgdesk.org import access, changes, departments, groups, roles
from orgdesk.org.models import Grant, Role
from orgdesk.tests.give import EVERYONE, ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-04.1")]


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
        return client.generic(method, f"/api/od/{path}", json.dumps(body or {}), "application/json")

    return send


@pytest.fixture
def project(workspace):
    def make(identifier):
        made = Project.objects.create(name=identifier, identifier=identifier, workspace=workspace, network=0)
        return {"project": str(made.id)}

    return make


@pytest.fixture
def web(project):
    return project("WEB")


@pytest.fixture
def it(sara):
    with changes.change(sara) as ch:
        return {"department": str(departments.create(ch, code="IT", name_en="IT").id)}


def person(user):
    return [{"kind": "person", "id": str(user.id)}]


def at(place):
    return f"grants/?place={json.dumps(place)}"


def refusal(response):
    return response.status_code, response.json()["code"]


@pytest.mark.fr("FR-04.3")
class TestRoles:
    def test_anyone_signed_in_reads_them(self, call, omar):
        answer = call("GET", "roles/").json()
        builtin = {"org_admin", "department_manager", "resolver", "project_manager", "member", "viewer"}
        assert {role["key"] for role in answer["results"]} == builtin
        assert {"key": "project.manage", "place_type": "project", "tier": 20} in answer["meta"]["permissions"]
        assert len(answer["meta"]["permissions"]) == len(CATALOGUE)
        omar.profile.language = "ar"
        omar.profile.save()
        [viewer] = [role for role in call("GET", "roles/?place_type=project").json()["results"] if role["tier"] == 5]
        assert viewer == {
            "id": viewer["id"],
            "key": "viewer",
            "name": {"en": "Viewer", "ar": "مشاهد", "label": "مشاهد"},
            "place_type": "project",
            "permissions": ["project.read"],
            "tier": 5,
            "is_builtin": True,
        }
        assert call("GET", "roles/?place_type=team").json()["results"] == []
        assert Client().get("/api/od/roles/").status_code == 401

    def test_one_from_first_to_last(self, call, omar):
        give(omar, ["org.roles.manage"], ORG)
        body = {"name": {"en": "Accountant"}, "place_type": "project", "tier": 5, "permissions": ["project.money.read"]}
        made = call("POST", "roles/", body)
        role = made.json()
        assert made.status_code == 201
        assert role == {
            "id": role["id"],
            "key": None,
            "name": {"en": "Accountant", "ar": "", "label": "Accountant"},
            "place_type": "project",
            "permissions": ["project.money.read", "project.read"],
            "tier": 5,
            "is_builtin": False,
        }
        address = f"roles/{role['id']}/"
        named = call("PATCH", address, {"name": {"ar": "محاسب"}, "place_type": "organization"}).json()
        assert named == role | {"name": {"en": "Accountant", "ar": "محاسب", "label": "Accountant"}}
        raised = call("PATCH", address, {"tier": 15}).json()
        assert raised["permissions"] == ["project.items.write", "project.money.read", "project.read"]
        assert call("PATCH", address, {"permissions": raised["permissions"]}).json() == raised, "sent as it was read"
        emptied = call("PATCH", address, {"permissions": []}).json()
        assert emptied["permissions"] == ["project.items.write", "project.read"]
        entries = AuditEntry.objects.filter(target_type="role")
        assert [entry.action for entry in entries.order_by("id")] == ["role.created"] + ["role.changed"] * 4
        assert "Accountant" not in json.dumps(list(entries.values()), default=str)

    def test_refusals_can_be_shown(self, call, omar):
        give(omar, ["org.roles.manage"], ORG)
        builtin = call("PATCH", f"roles/{roles.builtin('viewer').id}/", {"name": {"en": "Reader"}})
        assert refusal(builtin) == (409, "builtin_role")
        assert builtin.json()["message"].startswith("This role is built in")
        assert refusal(call("PATCH", f"roles/{uuid.uuid4()}/", {"tier": 5})) == (404, "not_found")
        body = {"name": {"en": "x"}, "place_type": "project", "tier": 15, "permissions": ["project.read"]}
        for key in ("project.manage", "org.access.manage", "project.unheard_of"):
            response = call("POST", "roles/", body | {"permissions": [key]})
            assert refusal(response) == (422, "wrong_permission")
            assert response.json()["details"] == {"permissions": [key]}
        for change in ({"name": {}}, {"place_type": "team"}, {"tier": 10}, {"tier": None}, {"permissions": "x"}):
            response = call("POST", "roles/", body | change)
            assert refusal(response) == (422, "invalid")
            assert response.json()["details"]["fields"].keys() == change.keys()
        assert not Role.objects.filter(name_en="x").exists()

    def test_changing_them_needs_the_permission(self, call, omar):
        give(omar, [key for key in CATALOGUE if key.startswith("org.") and key != "org.roles.manage"], ORG)
        body = {"name": {"en": "x"}, "place_type": "organization", "permissions": ["org.audit.read"]}
        assert refusal(call("POST", "roles/", body)) == (403, "forbidden")
        for id in (roles.builtin("viewer").id, uuid.uuid4()):
            assert refusal(call("PATCH", f"roles/{id}/", body)) == (403, "forbidden")


class TestGrants:
    def test_one_from_first_to_last(self, call, omar, sara, web):
        give(omar, "project_manager", web)
        role = roles.builtin("member")
        made = call("POST", "grants/", {"role": str(role.id), "audience": person(sara), "place": web, "reason": "New"})
        grant = made.json()
        assert made.status_code == 201
        assert grant == {
            "id": grant["id"],
            "role": {"id": str(role.id), "key": "member", "name": {"en": "Member", "ar": "عضو", "label": "Member"}},
            "audience": [{"kind": "person", "id": str(sara.id), "label": "Sara"}],
            "place": web,
            "by": {"id": str(omar.id), "display_name": "Omar"},
            "since": grant["since"],
        }
        assert access.tier(sara.id, web["project"]) == 15
        own, listed = call("GET", at(web)).json()["results"]
        assert (own["role"]["key"], own["by"], listed) == ("project_manager", None, grant)

        assert call("DELETE", f"grants/{grant['id']}/", {"reason": "She left"}).status_code == 204
        assert access.tier(sara.id, web["project"]) == 0
        assert len(call("GET", at(web)).json()["results"]) == 1
        assert refusal(call("DELETE", f"grants/{grant['id']}/")) == (404, "not_found")
        created, revoked = AuditEntry.objects.filter(target_type="grant").order_by("id")
        assert (created.reason, revoked.reason, revoked.actor_id) == ("New", "She left", omar.id)
        assert "Sara" not in json.dumps([created.after, revoked.before])

    def test_the_audience_is_shown_by_name(self, call, omar, sara, web, it, django_assert_max_num_queries):
        give(omar, "org_admin", ORG)
        with changes.change(sara) as ch:
            group = groups.create(ch, name_ar="التصميم")
        everybody = [*person(sara), {"kind": "group", "id": str(group.id)}, EVERYONE]
        everybody.append({"kind": "department", "id": it["department"]})
        body = {"role": str(roles.builtin("viewer").id), "audience": everybody, "place": web, "reason": "Open to all"}
        shown = call("POST", "grants/", body).json()["audience"]
        assert {entry["label"]: entry["kind"] for entry in shown} == {
            "Sara": "person",
            "التصميم": "group",
            "Everyone": "everyone",
            "IT": "department",
        }
        with django_assert_max_num_queries(100) as one:
            call("GET", at(web))
        for user in (sara, omar):
            give(user, "member", web)
        with django_assert_max_num_queries(len(one)):
            assert len(call("GET", at(web)).json()["results"]) == 3

    def test_the_list_is_of_one_place(self, call, omar, sara, web, it):
        give(omar, "org_admin", ORG)
        give(sara, "viewer", web)
        give(sara, "resolver", it)
        for place, key in ((ORG, "org_admin"), (web, "viewer"), (it, "resolver")):
            [row] = call("GET", at(place)).json()["results"]
            assert (row["role"]["key"], row["place"]) == (key, place)

    def test_what_cannot_be_granted(self, call, omar, sara, web):
        give(omar, "org_admin", ORG)
        body = {"role": str(roles.builtin("member").id), "audience": person(sara), "place": web}
        for change, code in [
            ({"place": ORG}, "wrong_place"),
            ({"role": str(uuid.uuid4())}, "invalid"),
            ({"audience": []}, "invalid"),
            ({"audience": [{"kind": "person"}]}, "invalid"),
            ({"audience": [{"kind": "group", "id": str(sara.id)}]}, "invalid"),
            ({"audience": [{"kind": "team", "id": str(sara.id)}]}, "invalid"),
            ({"place": {"project": "x"}}, "invalid"),
            ({"place": None}, "invalid"),
        ]:
            assert refusal(call("POST", "grants/", body | change)) == (422, code), change
        assert refusal(call("POST", "grants/", body | {"place": {"project": str(uuid.uuid4())}})) == (404, "not_found")
        assert refusal(call("GET", "grants/")) == (422, "invalid")
        assert refusal(call("POST", "grants/", [1])) == (422, "invalid")
        sara.is_active = False
        sara.save()
        assert refusal(call("POST", "grants/", body)) == (422, "invalid")
        assert Grant.objects.count() == 1

    @pytest.mark.fr("FR-04.13")
    def test_nothing_is_told_to_those_who_may_not_decide(self, call, omar, sara, web, it, project):
        """A place, a role or a grant that exists is refused exactly like one that does not."""
        own = project("OWN")
        give(omar, "project_manager", own)
        give(omar, "member", web)
        give(omar, "resolver", it)
        hidden = give(sara, "viewer", web)
        answers = set()
        for place in (web, it, ORG, {"project": str(uuid.uuid4())}, {"department": str(uuid.uuid4())}):
            refused = [call("GET", at(place))]
            for role, who in ((roles.builtin("member").id, sara.id), (uuid.uuid4(), uuid.uuid4())):
                body = {"role": str(role), "audience": [{"kind": "person", "id": str(who)}], "place": place}
                refused.append(call("POST", "grants/", body))
            answers |= {(response.status_code, response.content) for response in refused}
        assert [status for status, _ in answers] == [403]
        closed, missing = (call("DELETE", f"grants/{id}/") for id in (hidden.id, uuid.uuid4()))
        assert refusal(closed) == (404, "not_found")
        assert closed.content == missing.content
        assert access.tier(sara.id, web["project"]) == 5
        assert call("GET", at(own)).status_code == 200


def test_who_decides_about_access_everywhere_can_choose_any_place(call, it, web, omar):
    """Also a project without a manager, which nobody else could give one. They learn its name and nothing else."""
    give(omar, "project_manager", web)
    assert call("GET", "places/").status_code == 403, "deciding about one project is not enough"

    give(omar, ["org.access.manage"], ORG)
    assert call("GET", "places/").json()["results"] == [
        {"kind": "department", "id": it["department"], "label": "IT"},
        {"kind": "project", "id": web["project"], "label": "WEB"},
    ]
