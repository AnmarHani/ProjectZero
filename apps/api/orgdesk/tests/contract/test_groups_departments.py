# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone

from orgdesk.core.audit_models import AuditEntry
from orgdesk.org import changes, departments, groups
from orgdesk.org.models import Department, Grant, Group
from orgdesk.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-03.1")]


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
        return client.generic(method, f"/api/od/{path}", json.dumps(body), "application/json")

    return send


@pytest.fixture
def allow(omar):
    """`allow("org.groups.manage", ORG)`: Omar holds this permission there. Nobody holds any other."""
    return lambda permission, place: give(omar, [permission], place)


@pytest.fixture
def add(omar):
    """`add(departments, code="IT")`, `add(groups, member)`: made by the service, with a name if none is given."""

    def make(service, *members, **values):
        with changes.change(omar, "test") as ch:
            made = service.create(ch, **{"name_en": values.get("code", "Approvers"), **values})
            for member in members:
                service.add_member(ch, made, member)
        return made

    return make


def names(response):
    assert response.status_code == 200
    return [row["name"]["label"] for row in response.json()["results"]]


def test_a_group_from_first_to_last(call, allow, sara):
    allow("org.groups.manage", ORG)
    made = call("POST", "groups/", {"name": {"en": "", "ar": "المعتمدون"}})
    group = made.json()
    assert made.status_code == 201
    assert group == {"id": group["id"], "name": {"en": "", "ar": "المعتمدون", "label": "المعتمدون"}, "member_count": 0}

    address = f"groups/{group['id']}/"
    renamed = call("PATCH", address, {"name": {"en": "Approvers", "ar": "المعتمدون"}}).json()
    assert renamed["name"] == {"en": "Approvers", "ar": "المعتمدون", "label": "Approvers"}
    for _ in range(2):
        assert call("POST", f"{address}members/", {"person": str(sara.id)}).status_code == 204
    assert call("GET", f"{address}members/").json()["results"] == [{"id": str(sara.id), "display_name": "Sara"}]
    assert call("GET", "groups/").json()["results"] == [renamed | {"member_count": 1}]

    for _ in range(2):
        assert call("DELETE", f"{address}members/", {"person": str(sara.id)}).status_code == 204
    assert call("GET", f"{address}members/").json()["results"] == []
    assert call("DELETE", address).status_code == 204
    assert names(call("GET", "groups/")) == []
    assert call("DELETE", address).status_code == 404


@pytest.mark.fr("FR-03.1")
def test_a_department_and_its_members(call, allow, sara):
    allow("org.departments.manage", ORG)
    made = call("POST", "departments/", {"name": {"en": "Information technology"}, "code": "IT"})
    department = made.json()
    assert (made.status_code, department["code"], department["member_count"]) == (201, "IT", 0)
    address = f"departments/{department['id']}/"
    renamed = call("PATCH", address, {"name": {"en": "IT services"}, "code": "ITS"}).json()
    assert (renamed["name"]["label"], renamed["code"]) == ("IT services", "IT"), "a code never changes"

    assert call("POST", f"{address}members/", {"person": str(sara.id)}).status_code == 204
    assert call("GET", f"{address}members/").json()["results"] == [{"id": str(sara.id), "display_name": "Sara"}]
    assert call("DELETE", f"{address}members/", {"person": str(sara.id)}).status_code == 204
    assert call("GET", "departments/").json()["results"] == [renamed]


@pytest.mark.parametrize(
    ("path", "body", "field"),
    [
        ("groups/", {}, "name"),
        ("groups/", {"name": {"en": " ", "ar": ""}}, "name"),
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
        (Group, {}),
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
    members = f"groups/{add(groups, sara).id}/members/"
    sara.is_active = False
    sara.save()
    assert call("GET", members).json()["results"] == []
    assert call("GET", "groups/").json()["results"][0]["member_count"] == 0
    bot = make_user("bot@example.com", is_bot=True)
    for person in (sara.id, bot.id, uuid.uuid4()):
        assert call("POST", members, {"person": str(person)}).status_code == 422
    assert call("DELETE", members, {"person": str(sara.id)}).status_code == 204
    assert not Group.objects.get().members.exists()


def test_a_group_in_use_stays(call, allow, add, sara):
    allow("org.groups.manage", ORG)
    group, it = add(groups, sara), add(departments, code="IT")
    given = give([{"kind": "group", "id": group.id}], "resolver", {"department": it.id})
    response = call("DELETE", f"groups/{group.id}/")
    assert (response.status_code, response.json()["code"]) == (409, "group_in_use")
    assert response.json()["message"].startswith("This group is in use")
    assert group.members.count() == 1
    with changes.automatic():
        Grant.objects.filter(id=given.id).update(revoked_at=timezone.now())
    assert call("DELETE", f"groups/{group.id}/").status_code == 204, "a role that was taken back does not count"
    assert not given.audience.entries.exists()


def test_lists_are_sorted_by_the_name_shown_and_come_in_pages(call, allow, add, omar):
    allow("org.groups.manage", ORG)
    for values in ({"name_en": "beta", "name_ar": "أ"}, {"name_en": "Gamma", "name_ar": "ج"}, {"name_en": "Alpha"}):
        add(groups, **values)
    assert names(call("GET", "groups/")) == ["Alpha", "beta", "Gamma"]
    first = call("GET", "groups/?per_page=2").json()
    assert [row["name"]["en"] for row in first["results"]] == ["Alpha", "beta"]
    assert names(call("GET", f"groups/?per_page=2&cursor={first['next_cursor']}")) == ["Gamma"]
    omar.profile.language = "ar"
    omar.profile.save()
    assert names(call("GET", "groups/")) == ["Alpha", "أ", "ج"]


def test_each_change_is_recorded_once_and_without_names(omar, sara):
    for service, kind in ((groups, "group"), (departments, "department")):
        values = {"code": "SECRET"} if kind == "department" else {}
        with changes.change(omar, "a reason") as ch:
            made = service.create(ch, name_en="Secret name", **values)
            assert ch.affected_users == set()
            for _ in range(2):
                service.add_member(ch, made, sara)
            assert ch.affected_users == {sara.id}
            service.rename(ch, made, name_ar="Secret name")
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


def test_deleting_a_group_touches_everyone_in_it(omar, sara, add):
    group = add(groups, sara, omar)
    with changes.change(omar) as ch:
        groups.delete(ch, group)
    assert ch.affected_users == {sara.id, omar.id}
    assert AuditEntry.objects.latest("id").action == "group.deleted"


@pytest.mark.fr("FR-04.13")
class TestWhoMayNot:
    def test_nothing_without_the_permission(self, call, add, sara, omar):
        """Also what does not exist is refused, so the answer does not tell what exists."""
        group, department = add(groups, omar), add(departments, omar, code="IT")
        body = {"name": {"en": "x"}, "code": "XX", "person": str(sara.id)}
        calls = [("GET", "groups/"), ("POST", "groups/"), ("POST", "departments/")]
        for id in (group.id, department.id, uuid.uuid4()):
            calls += [("PATCH", f"groups/{id}/"), ("DELETE", f"groups/{id}/"), ("PATCH", f"departments/{id}/")]
            calls += [(method, f"groups/{id}/members/") for method in ("GET", "POST", "DELETE")]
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

    @pytest.mark.fr("FR-03.4")
    def test_a_manager_changes_the_members_of_their_own_department_only(self, call, allow, add, sara):
        own, other = add(departments, code="IT"), add(departments, code="HR")
        allow("dept.members.manage", {"department": own.id})
        for method, done in [("GET", 200), ("POST", 204), ("DELETE", 204)]:
            assert call(method, f"departments/{own.id}/members/", {"person": str(sara.id)}).status_code == done
            assert call(method, f"departments/{other.id}/members/", {"person": str(sara.id)}).status_code == 403


@pytest.mark.fr("FR-03.2")
class TestPerson:
    def test_belongs_to_any_number_of_both(self, call, allow, add, sara):
        allow("org.people.manage", ORG)
        old, new = add(groups, sara, name_en="Old"), add(groups, name_en="New")
        it, hr = add(departments, sara, code="IT"), add(departments, code="HR")
        wanted = {"groups": [str(new.id)], "departments": [str(it.id), str(hr.id)]}
        answer = call("PATCH", f"people/{sara.id}/", wanted).json()
        assert answer["groups"] == [{"id": str(new.id), "name": {"en": "New", "ar": "", "label": "New"}}]
        assert [(row["id"], row["code"]) for row in answer["departments"]] == [(str(hr.id), "HR"), (str(it.id), "IT")]
        assert not old.members.exists()
        changed = AuditEntry.objects.order_by("-id")[:3]
        assert {entry.action for entry in changed} == {
            "group.member_added",
            "group.member_removed",
            "department.member_added",
        }
        assert call("PATCH", f"people/{sara.id}/", {"groups": []}).json()["departments"] == answer["departments"]
        assert call("PATCH", f"people/{sara.id}/", {"groups": [str(uuid.uuid4())]}).status_code == 422

    def test_where_they_belong_is_shown_to_who_manages_people(self, call, allow, add, sara, omar):
        add(groups, sara, omar)
        for person in (sara, omar):
            assert not {"groups", "departments"} & call("GET", f"people/{person.id}/").json().keys()
        allow("org.people.manage", ORG)
        assert len(call("GET", f"people/{sara.id}/").json()["groups"]) == 1


@pytest.mark.fr("FR-03.5")
@pytest.mark.parametrize("permission", ["dept.types.manage", "dept.access.grant", "org.access.manage"])
def test_who_puts_people_on_lists_sees_what_to_choose_from(call, allow, add, sara, omar, permission):
    approvers, it = add(groups, sara, omar), add(departments, sara, code="IT")
    nobody = add(groups, name_en="Nobody yet")
    assert call("GET", "audience-options/").status_code == 403, "a member of both, who decides nothing"

    allow(permission, ORG if permission.startswith("org.") else {"department": it.id})
    sara.is_active = False
    sara.save(update_fields=["is_active"])
    assert sorted(call("GET", "audience-options/").json()["results"], key=lambda row: row["label"]) == [
        {"kind": "group", "id": str(approvers.id), "label": "Approvers", "members": [str(omar.id)]},
        {"kind": "department", "id": str(it.id), "label": "IT", "members": []},
        {"kind": "group", "id": str(nobody.id), "label": "Nobody yet", "members": []},
    ]
