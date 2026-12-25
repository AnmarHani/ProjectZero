# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.test import Client

from projectzero.core.audit_models import AuditEntry
from projectzero.core.permissions import CATALOGUE, ORG_ADMINS_MANAGE
from projectzero.org import access, changes, departments, roles, teams
from projectzero.org.models import Grant, ProjectPlace, Role
from projectzero.tests.desk import caller, desk, publish, step, with_steps  # noqa: F401
from projectzero.tests.give import EVERYONE, ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]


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


@pytest.mark.feature("access")
class TestRoles:
    def test_anyone_signed_in_reads_them(self, call, omar):
        answer = call("GET", "roles/").json()
        builtin = {"requester", "reader", "editor", "resolver", "maintainer", "manager", "admin", "owner"}
        assert {role["key"] for role in answer["results"]} == builtin
        meta = answer["meta"]["permissions"]
        assert {"key": "project.manage", "acts_on": ["project"], "tier": 20, "direct": False} in meta
        assert {
            "key": "dept.access.grant",
            "acts_on": ["department", "folder", "type"],
            "tier": None,
            "direct": False,
        } in meta
        assert {"key": "type.requests.read", "acts_on": ["type"], "tier": None, "direct": True} in meta
        assert len(meta) == len(CATALOGUE)
        omar.profile.language = "ar"
        omar.profile.save()
        [reader] = [role for role in call("GET", "roles/").json()["results"] if role["key"] == "reader"]
        assert reader == {
            "id": reader["id"],
            "key": "reader",
            "name": {"en": "Reader", "ar": "قارئ", "label": "قارئ"},
            "permissions": ["project.read", "type.requests.read"],
            "tier": 5,
            "is_builtin": True,
        }
        assert Client().get("/api/pz/roles/").status_code == 401

    def test_one_from_first_to_last(self, call, omar):
        give(omar, ["org.roles.manage"], ORG)
        made = call("POST", "roles/", {"name": {"en": "Accountant"}, "permissions": ["project.money.read"]})
        role = made.json()
        assert made.status_code == 201
        assert role == {
            "id": role["id"],
            "key": None,
            "name": {"en": "Accountant", "ar": "", "label": "Accountant"},
            "permissions": ["project.money.read", "project.read"],
            "tier": 5,
            "is_builtin": False,
        }
        address = f"roles/{role['id']}/"
        named = call("PATCH", address, {"name": {"ar": "محاسب"}}).json()
        assert named == role | {"name": {"en": "Accountant", "ar": "محاسب", "label": "Accountant"}}
        raised = call("PATCH", address, {"permissions": ["project.money.read", "project.items.write"]}).json()
        assert (raised["permissions"], raised["tier"]) == (
            ["project.items.write", "project.money.read", "project.read"],
            15,
        )
        assert call("PATCH", address, {"permissions": raised["permissions"]}).json() == raised, "sent as it was read"
        anywhere = {"permissions": ["dept.requests.read_all", "org.audit.read"]}
        refused = call("PATCH", address, anywhere)
        assert refusal(refused) == (403, "cannot_grant_more_than_you_hold"), "a key of the organization acts only there"
        give(omar, ["org.audit.read"], ORG)
        anywhere = call("PATCH", address, anywhere).json()
        assert (anywhere["permissions"], anywhere["tier"]) == (["dept.requests.read_all", "org.audit.read"], None)
        entries = AuditEntry.objects.filter(target_type="role")
        assert [entry.action for entry in entries.order_by("id")] == ["role.created"] + ["role.changed"] * 4
        assert "Accountant" not in json.dumps(list(entries.values()), default=str)

    def test_refusals_can_be_shown(self, call, omar):
        give(omar, ["org.roles.manage"], ORG)
        builtin = call("PATCH", f"roles/{roles.builtin('reader').id}/", {"name": {"en": "Viewer"}})
        assert refusal(builtin) == (409, "builtin_role")
        assert builtin.json()["message"].startswith("This role is built in")
        assert refusal(call("PATCH", f"roles/{uuid.uuid4()}/", {"name": {"en": "x"}})) == (404, "not_found")
        body = {"name": {"en": "x"}, "permissions": ["project.read"]}
        for key in ("project.unheard_of", "org"):
            response = call("POST", "roles/", body | {"permissions": [key]})
            assert refusal(response) == (422, "wrong_permission")
            assert response.json()["details"] == {"permissions": [key]}
        for change in ({"name": {}}, {"permissions": []}, {"permissions": "x"}):
            response = call("POST", "roles/", body | change)
            assert refusal(response) == (422, "invalid")
            assert response.json()["details"]["fields"].keys() == change.keys()
        assert not Role.objects.filter(name_en="x").exists()

    def test_changing_them_needs_the_permission(self, call, omar):
        # A custom role can hold all the other organization permissions except the one reserved for the Owner.
        others = [
            key for key in CATALOGUE if key.startswith("org.") and key not in {"org.roles.manage", ORG_ADMINS_MANAGE}
        ]
        give(omar, others, ORG)
        body = {"name": {"en": "x"}, "permissions": ["org.audit.read"]}
        assert refusal(call("POST", "roles/", body)) == (403, "forbidden")
        for id in (roles.builtin("reader").id, uuid.uuid4()):
            assert refusal(call("PATCH", f"roles/{id}/", body)) == (403, "forbidden")


ORGANIZATION = {"kind": "organization", "id": None, "label": "The whole organization"}


class TestGrants:
    def test_one_from_first_to_last(self, call, omar, sara, web):
        give(omar, "manager", web)
        role, reader = roles.builtin("editor"), roles.builtin("reader")
        made = call("POST", "grants/", {"role": str(role.id), "audience": person(sara), "place": web, "reason": "New"})
        grant = made.json()
        assert made.status_code == 201
        assert grant == {
            "id": grant["id"],
            "role": {"id": str(role.id), "key": "editor", "name": {"en": "Editor", "ar": "محرّر", "label": "Editor"}},
            "audience": [{"kind": "person", "id": str(sara.id), "label": "Sara", "detail": None}],
            "source": {"kind": "here", "place": None, "step": None},
            "can_change": True,
            "opens_requests": False,
            "by": {"id": str(omar.id), "display_name": "Omar"},
            "since": grant["since"],
        }
        assert access.tier(sara.id, web["project"]) == 15
        answer = call("GET", at(web)).json()
        assert answer["place"] == {"kind": "project", "id": web["project"], "label": "WEB", "above": [ORGANIZATION]}
        assert answer["can"] == ["give"]
        assert [(each["key"], each["meaning"]) for each in answer["roles"]] == [
            ("editor", "Reads and edits its work items."),
            ("maintainer", "Edits work items and sets up the project."),
            ("manager", "Runs the project, deletes it and decides who has access."),
            ("reader", "Reads this project."),
        ]
        own, listed = answer["results"]
        assert (own["role"]["key"], own["by"], listed) == ("manager", None, grant)

        changed = call("PATCH", f"grants/{grant['id']}/", {"role": str(reader.id), "reason": "Reads only"})
        assert (changed.status_code, changed.json()["role"]["key"], changed.json()["id"]) == (
            200,
            "reader",
            grant["id"],
        )
        assert access.tier(sara.id, web["project"]) == 5
        assert call("DELETE", f"grants/{grant['id']}/", {"reason": "She left"}).status_code == 204
        assert access.tier(sara.id, web["project"]) == 0
        assert len(call("GET", at(web)).json()["results"]) == 1
        assert refusal(call("DELETE", f"grants/{grant['id']}/")) == (404, "not_found")
        assert refusal(call("PATCH", f"grants/{grant['id']}/", {"role": str(reader.id)})) == (404, "not_found")
        entries = AuditEntry.objects.filter(target_type="grant").order_by("id")
        assert [(entry.action, entry.reason) for entry in entries] == [
            ("grant.created", "New"),
            ("grant.changed", "Reads only"),
            ("grant.revoked", "She left"),
        ]
        assert entries[1].after["role_id"] == str(reader.id)
        assert "Sara" not in json.dumps([entry.after or entry.before for entry in entries])

    def test_a_role_is_changed_only_to_one_the_caller_may_give(self, call, omar, sara, web):
        give(omar, "editor", web)
        give(omar, ["project.access.grant"], web)
        given = give(sara, "reader", web)
        response = call("PATCH", f"grants/{given.id}/", {"role": str(roles.builtin("manager").id)})
        assert refusal(response) == (403, "cannot_grant_more_than_you_hold")
        assert Grant.objects.get(id=given.id).role.key == "reader"
        assert call("PATCH", f"grants/{given.id}/", {"role": str(roles.builtin("editor").id)}).status_code == 200

    def test_the_audience_is_shown_by_name(self, call, omar, sara, web, it, django_assert_max_num_queries):
        give(omar, "admin", ORG)
        with changes.change(sara, "test") as ch:
            team = teams.create(ch, name_ar="التصميم")
            teams.add_member(ch, team, sara)
        everybody = [*person(sara), {"kind": "team", "id": str(team.id)}, EVERYONE]
        everybody.append({"kind": "department", "id": it["department"]})
        body = {"role": str(roles.builtin("reader").id), "audience": everybody, "place": web, "reason": "Open to all"}
        shown = call("POST", "grants/", body).json()["audience"]
        assert {entry["label"]: (entry["kind"], entry["detail"]) for entry in shown} == {
            "Sara": ("person", None),
            "التصميم": ("team", 1),
            "Everyone": ("everyone", None),
            "IT": ("department", 0),
        }
        with django_assert_max_num_queries(100) as one:
            call("GET", at(web))
        for user in (sara, omar):
            give(user, "editor", web)
        with django_assert_max_num_queries(len(one)):
            rows = call("GET", at(web)).json()["results"]
        assert [row["source"]["kind"] for row in rows] == ["here", "here", "here", "above"], "Omar's Admin"

    @pytest.mark.feature("access")
    def test_the_rows_of_a_place_are_its_own_the_default_and_those_from_above(self, call, omar, sara, web, it):
        give(omar, "admin", ORG)
        give(sara, "reader", web)
        give(sara, "resolver", it)
        for place, key in ((ORG, "admin"), (web, "reader"), (it, "resolver")):
            [row] = [row for row in call("GET", at(place)).json()["results"] if row["source"]["kind"] == "here"]
            assert row["role"]["key"] == key
        rows = call("GET", at(it)).json()["results"]
        assert [(row["source"]["kind"], row["role"]["key"], row["opens_requests"]) for row in rows] == [
            ("here", "resolver", True),
            ("default", "reader", False),
            ("above", "admin", False),
        ], "reading a department opens none of its requests"
        assert rows[2]["source"]["place"] == ORGANIZATION and not rows[2]["can_change"]

    def test_a_place_is_named_only_to_who_finds_it(self, call, omar, web, it):
        """Who decides about access everywhere is not told the name of a project they cannot open."""
        with changes.automatic():
            ProjectPlace.objects.update_or_create(
                project_id=web["project"], defaults={"department_id": it["department"]}
            )
        give(omar, ["org.access.manage"], ORG)
        place = call("GET", at(web)).json()["place"]
        assert (place["label"], [above["label"] for above in place["above"]]) == (None, ["IT", ORGANIZATION["label"]])
        give(omar, "reader", web)
        assert call("GET", at(web)).json()["place"]["label"] == "WEB"

    @pytest.mark.feature("access")
    def test_what_cannot_be_granted(self, call, omar, sara, web):
        give(omar, "owner", ORG)
        body = {"role": str(roles.builtin("editor").id), "audience": person(sara), "place": web}
        manager = {"role": str(roles.builtin("manager").id)}
        admin = {"role": str(roles.builtin("admin").id), "place": ORG}
        for change, code in [
            ({"role": str(roles.builtin("resolver").id)}, "wrong_place"),
            (manager | {"place": ORG}, "not_on_the_organization"),
            (admin | {"audience": [EVERYONE]}, "admin_needs_named_people"),
            ({"role": str(uuid.uuid4())}, "invalid"),
            ({"audience": []}, "invalid"),
            ({"audience": [{"kind": "person"}]}, "invalid"),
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

    @pytest.mark.feature("access")
    def test_nothing_is_told_to_those_who_may_not_decide(self, call, omar, sara, web, it, project):
        """A place, a role or a grant that exists is refused exactly like one that does not."""
        own = project("OWN")
        give(omar, "manager", own)
        give(omar, "editor", web)
        give(omar, "resolver", it)
        hidden = give(sara, "reader", web)
        answers = set()
        for place in (web, it, ORG, {"project": str(uuid.uuid4())}, {"department": str(uuid.uuid4())}):
            refused = [call("GET", at(place))]
            for role, who in ((roles.builtin("editor").id, sara.id), (uuid.uuid4(), uuid.uuid4())):
                body = {"role": str(role), "audience": [{"kind": "person", "id": str(who)}], "place": place}
                refused.append(call("POST", "grants/", body))
            answers |= {(response.status_code, response.content) for response in refused}
        assert [status for status, _ in answers] == [403]
        for method, body in (("DELETE", {}), ("PATCH", {"role": str(roles.builtin("reader").id)})):
            closed, missing = (call(method, f"grants/{id}/", body) for id in (hidden.id, uuid.uuid4()))
            assert refusal(closed) == (404, "not_found")
            assert closed.content == missing.content
        assert access.tier(sara.id, web["project"]) == 5
        assert call("GET", at(own)).status_code == 200


def test_who_decides_about_access_everywhere_can_choose_any_place(call, it, web, omar):
    """Also a project without a manager, which nobody else could give one. They learn its name and nothing else."""
    give(omar, "manager", web)
    assert call("GET", "places/").status_code == 403, "deciding about one project is not enough"

    give(omar, ["org.access.manage"], ORG)
    assert call("GET", "places/").json()["results"] == [
        {"kind": "department", "id": it["department"], "label": "IT"},
        {"kind": "project", "id": web["project"], "label": "WEB"},
    ]


@pytest.mark.feature("access")
@pytest.mark.feature("access")
def test_approvers_are_listed_under_their_step(desk):  # noqa: F811
    manager = caller(desk.mona)
    form = with_steps(step("Budget", *person(desk.sara)))
    request_type = publish(desk.mona, desk.it, name={"en": "Equipment", "ar": ""}, form=form)
    place = {"type": str(request_type.id)}

    response = manager("GET", at(place))
    assert response.status_code == 200, response.content
    result = response.json()
    [approver] = [row for row in result["results"] if row["role"]["key"] == "approver"]
    assert approver["id"] is None and not approver["can_change"]
    assert approver["source"]["kind"] == "step"
    assert approver["source"]["step"]["number"] == 1
    assert approver["source"]["step"]["name"]["en"] == "Budget"
    assert [(entry["kind"], entry["id"]) for entry in approver["audience"]] == [("person", str(desk.sara.id))]
    assert "approver" not in {role["key"] for role in result["roles"]}
    assert not Role.objects.filter(key="approver").exists()
