# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, departments, teams
from projectzero.org.models import Department, Grant, Team
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("departments")]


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
        return client.generic(method, f"/api/pz/{path}", json.dumps(body), "application/json")

    return send


@pytest.fixture
def allow(omar):
    """`allow("org.groups.manage", ORG)`: Omar holds this permission there. Nobody holds any other."""
    return lambda permission, place: give(omar, [permission], place)


@pytest.fixture
def add(omar):
    """`add(departments, code="IT")`, `add(teams, member)`: made by the service, with a name if none is given."""

    def make(service, *members, **values):
        with changes.change(omar, "test") as ch:
            made = service.create(ch, **{"name_en": values.get("code", "Approvers"), **values})
            for member in members:
                if service is departments:
                    departments.join(ch, made, member)
                else:
                    service.add_member(ch, made, member)
        return made

    return make


def names(response):
    assert response.status_code == 200
    return [row["name"]["label"] for row in response.json()["results"]]


def test_a_team_from_first_to_last(call, allow, sara):
    allow("org.groups.manage", ORG)
    made = call("POST", "teams/", {"name": {"en": "", "ar": "المعتمدون"}})
    team = made.json()
    assert made.status_code == 201
    assert team == {
        "id": team["id"],
        "name": {"en": "", "ar": "المعتمدون", "label": "المعتمدون"},
        "department": None,
        "member_count": 0,
        "can_ask": False,
        "waiting": 0,
    }
    assert call("GET", f"teams/{team['id']}/").json() == team

    address = f"teams/{team['id']}/"
    renamed = call("PATCH", address, {"name": {"en": "Approvers", "ar": "المعتمدون"}}).json()
    assert renamed["name"] == {"en": "Approvers", "ar": "المعتمدون", "label": "Approvers"}
    for _ in range(2):
        assert call("POST", f"{address}members/", {"person": str(sara.id)}).status_code == 204
    member = {"id": str(sara.id), "display_name": "Sara", "is_lead": False}
    assert call("GET", f"{address}members/").json()["results"] == [member]
    assert call("GET", "teams/").json()["results"] == [renamed | {"member_count": 1, "leads": []}]

    for _ in range(2):
        assert call("DELETE", f"{address}members/", {"person": str(sara.id)}).status_code == 204
    assert call("GET", f"{address}members/").json()["results"] == []
    assert call("DELETE", address).status_code == 204
    assert names(call("GET", "teams/")) == []
    assert call("DELETE", address).status_code == 404


@pytest.mark.feature("departments")
def test_a_department_and_its_members(call, allow, omar, sara):
    allow("org.departments.manage", ORG)
    made = call("POST", "departments/", {"name": {"en": "Information technology"}, "code": "IT"})
    department = made.json()
    assert (made.status_code, department["code"], department["member_count"]) == (201, "IT", 0)
    address = f"departments/{department['id']}/"
    renamed = call("PATCH", address, {"name": {"en": "IT services"}, "code": "ITS"}).json()
    assert (renamed["name"]["label"], renamed["code"]) == ("IT services", "IT"), "a code never changes"

    give(omar, "reader", {"department": department["id"]})
    assert call("POST", f"{address}members/", {"person": str(sara.id)}).status_code == 204
    assert call("GET", f"{address}members/").json()["results"] == [{"id": str(sara.id), "display_name": "Sara"}]
    assert call("DELETE", f"{address}members/", {"person": str(sara.id)}).status_code == 204
    assert call("GET", "departments/").json()["results"] == [renamed]


@pytest.mark.parametrize(
    ("path", "body", "field"),
    [
        ("teams/", {}, "name"),
        ("teams/", {"name": {"en": " ", "ar": ""}}, "name"),
        ("departments/", {"name": {}, "code": "IT"}, "name"),
        ("departments/", {"name": {"en": "IT"}}, "code"),
        *(("departments/", {"name": {"en": "IT"}, "code": code}, "code") for code in ("I", "it", "TOOLONG", "I-T")),
    ],
)
def test_what_cannot_be_created(call, allow, path, body, field):
    allow("org.groups.manage", ORG)
    allow("org.departments.manage", ORG)
    response = call("POST", path, body)
    assert (response.status_code, response.json()["code"]) == (422, "invalid")
    assert response.json()["details"]["fields"].keys() == {field}


def test_a_code_belongs_to_one_department(call, allow, add):
    allow("org.departments.manage", ORG)
    add(departments, code="IT")
    response = call("POST", "departments/", {"name": {"en": "Italy"}, "code": "IT"})
    assert (response.status_code, response.json()["code"]) == (409, "code_taken")
    assert response.json()["message"] == "Another department already has the code IT. Choose a different one."


def test_what_the_database_refuses(add):
    department = add(departments, code="IT")
    for model, values in [
        (Team, {}),
        (Department, {"code": "HR"}),
        (Department, {"code": "it", "name_en": "IT"}),
        (Department, {"code": "IT", "name_en": "IT"}),
    ]:
        with pytest.raises(IntegrityError), changes.automatic(), transaction.atomic():
            model.objects.create(**values)
    with pytest.raises(RuntimeError, match="changes.change"):
        department.save()


def test_only_active_people_are_added_listed_and_counted(call, allow, add, sara, make_user):
    allow("org.groups.manage", ORG)
    members = f"teams/{add(teams, sara).id}/members/"
    sara.is_active = False
    sara.save()
    assert call("GET", members).json()["results"] == []
    assert call("GET", "teams/").json()["results"][0]["member_count"] == 0
    bot = make_user("bot@example.com", is_bot=True)
    for person in (sara.id, bot.id, uuid.uuid4()):
        assert call("POST", members, {"person": str(person)}).status_code == 422
    assert call("DELETE", members, {"person": str(sara.id)}).status_code == 204
    assert not Team.objects.get().members.exists()


def test_a_team_in_use_stays(call, allow, add, sara):
    allow("org.groups.manage", ORG)
    team, it = add(teams, sara), add(departments, code="IT")
    given = give([{"kind": "team", "id": team.id}], "resolver", {"department": it.id})
    response = call("DELETE", f"teams/{team.id}/")
    assert (response.status_code, response.json()["code"]) == (409, "team_in_use")
    assert response.json()["message"].startswith("This team is in use")
    assert team.members.count() == 1
    with changes.automatic():
        Grant.objects.filter(id=given.id).update(revoked_at=timezone.now())
    assert call("DELETE", f"teams/{team.id}/").status_code == 204, "a role that was taken back does not count"
    assert not given.audience.entries.exists()


def test_lists_are_sorted_by_the_name_shown_and_come_in_pages(call, allow, add, omar):
    allow("org.groups.manage", ORG)
    for values in ({"name_en": "beta", "name_ar": "أ"}, {"name_en": "Gamma", "name_ar": "ج"}, {"name_en": "Alpha"}):
        add(teams, **values)
    assert names(call("GET", "teams/")) == ["Alpha", "beta", "Gamma"]
    first = call("GET", "teams/?per_page=2").json()
    assert [row["name"]["en"] for row in first["results"]] == ["Alpha", "beta"]
    assert names(call("GET", f"teams/?per_page=2&cursor={first['next_cursor']}")) == ["Gamma"]
    omar.profile.language = "ar"
    omar.profile.save()
    assert names(call("GET", "teams/")) == ["Alpha", "أ", "ج"]


def test_each_change_is_recorded_once_and_without_names(omar, sara):
    give(omar, ["org.access.manage"], ORG)
    for service, kind in ((teams, "team"), (departments, "department")):
        values = {"code": "SECRET"} if kind == "department" else {}
        with changes.change(omar, "a reason") as ch:
            made = service.create(ch, name_en="Secret name", **values)
            assert ch.affected_users == set()
            for _ in range(2):
                service.add_member(ch, made, sara)
            assert ch.affected_users == {sara.id}
            change = service.update if kind == "team" else service.rename
            change(ch, made, name_ar="Secret name")
            for _ in range(2):
                service.remove_member(ch, made, sara)
        entries = AuditEntry.objects.filter(target_type=kind).order_by("id")
        member = {"user_id": str(sara.id)}
        assert [(entry.action, entry.before, entry.after) for entry in entries] == [
            (f"{kind}.created", None, None),
            (f"{kind}.member_added", None, member),
            (f"{kind}.renamed", None, None),
            (f"{kind}.member_removed", member, None),
        ]
        assert {(entry.target_id, entry.actor_id) for entry in entries} == {(str(made.id), omar.id)}
        assert "secret" not in json.dumps(list(entries.values()), default=str).lower()


def test_deleting_a_team_touches_everyone_in_it(omar, sara, add):
    team = add(teams, sara, omar)
    with changes.change(omar) as ch:
        teams.delete(ch, team)
    assert ch.affected_users == {sara.id, omar.id}
    assert AuditEntry.objects.latest("id").action == "team.deleted"


@pytest.mark.feature("access")
class TestWhoMayNot:
    def test_nothing_without_the_permission(self, call, add, sara, omar):
        """Also what does not exist is refused, so the answer does not tell what exists."""
        department = add(departments, omar, code="IT")
        body = {"name": {"en": "x"}, "code": "XX", "person": str(sara.id)}
        calls = [("POST", "teams/"), ("POST", "departments/")]
        for id in (department.id, uuid.uuid4()):
            calls.append(("PATCH", f"departments/{id}/"))
            calls += [(method, f"departments/{id}/members/") for method in ("GET", "POST", "DELETE")]
        before = AuditEntry.objects.count()
        refused = {(call(method, path, body).status_code, call(method, path, body).content) for method, path in calls}
        assert [status for status, _ in refused] == [403]
        assert AuditEntry.objects.count() == before

    def test_departments_are_listed_to_those_who_belong_to_or_manage_them(self, call, allow, add, omar, sara):
        managed, _, _ = (
            add(departments, code="HR"),
            add(departments, omar, code="IT"),
            add(departments, sara, code="FIN"),
        )
        assert names(call("GET", "departments/")) == ["IT"]
        allow("dept.members.manage", {"department": managed.id})
        assert names(call("GET", "departments/")) == ["HR", "IT"]
        allow("org.departments.manage", ORG)
        assert names(call("GET", "departments/")) == ["FIN", "HR", "IT"]

    @pytest.mark.feature("departments")
    def test_a_manager_changes_the_members_of_their_own_department_only(self, call, allow, add, omar, sara):
        own, other = add(departments, code="IT"), add(departments, code="HR")
        allow("dept.members.manage", {"department": own.id})
        give(omar, "reader", {"department": own.id})
        for method, done in [("GET", 200), ("POST", 204), ("DELETE", 204)]:
            assert call(method, f"departments/{own.id}/members/", {"person": str(sara.id)}).status_code == done
            assert call(method, f"departments/{other.id}/members/", {"person": str(sara.id)}).status_code == 403


@pytest.mark.feature("departments")
class TestPerson:
    def test_belongs_to_any_number_of_both(self, call, allow, add, sara, omar):
        allow("org.people.manage", ORG)
        old, new = add(teams, sara, name_en="Old"), add(teams, name_en="New")
        it, hr = add(departments, sara, code="IT"), add(departments, code="HR")
        give(omar, "reader", {"department": hr.id})
        wanted = {"teams": [str(new.id)], "departments": [str(it.id), str(hr.id)]}
        answer = call("PATCH", f"people/{sara.id}/", wanted).json()
        assert answer["teams"] == [{"id": str(new.id), "name": {"en": "New", "ar": "", "label": "New"}}]
        assert [(row["id"], row["code"]) for row in answer["departments"]] == [(str(hr.id), "HR"), (str(it.id), "IT")]
        assert not old.members.exists()
        changed = AuditEntry.objects.order_by("-id")[:3]
        assert {entry.action for entry in changed} == {
            "team.member_added",
            "team.member_removed",
            "department.member_added",
        }
        assert call("PATCH", f"people/{sara.id}/", {"teams": []}).json()["departments"] == answer["departments"]
        assert call("PATCH", f"people/{sara.id}/", {"teams": [str(uuid.uuid4())]}).status_code == 422

    def test_where_they_belong_is_shown_to_who_manages_people(self, call, allow, add, sara, omar):
        add(teams, sara, omar)
        for person in (sara, omar):
            assert not {"teams", "departments"} & call("GET", f"people/{person.id}/").json().keys()
        allow("org.people.manage", ORG)
        assert len(call("GET", f"people/{sara.id}/").json()["teams"]) == 1


@pytest.mark.feature("departments")
@pytest.mark.parametrize("permission", ["dept.types.manage", "dept.access.grant", "org.access.manage"])
def test_who_puts_people_on_lists_sees_what_to_choose_from(call, allow, add, sara, omar, permission):
    approvers, it = add(teams, sara, omar), add(departments, sara, code="IT")
    nobody = add(teams, name_en="Nobody yet")
    assert call("GET", "audience-options/").status_code == 403, "a member of both, who decides nothing"

    allow(permission, ORG if permission.startswith("org.") else {"department": it.id})
    sara.is_active = False
    sara.save(update_fields=["is_active"])
    assert sorted(call("GET", "audience-options/").json()["results"], key=lambda row: row["label"]) == [
        {"kind": "team", "id": str(approvers.id), "label": "Approvers", "members": [str(omar.id)]},
        {"kind": "department", "id": str(it.id), "label": "IT", "members": []},
        {"kind": "team", "id": str(nobody.id), "label": "Nobody yet", "members": []},
    ]
