# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from datetime import timedelta

import pytest
from crum import set_current_request
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import RequestFactory
from django.utils import timezone

from orgdesk.core import hooks
from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.errors import Conflict, Invalid, Refused
from orgdesk.core.permissions import BUILTIN_ROLES
from orgdesk.org import access, audience, changes, departments, grants, groups, roles
from orgdesk.org.access import places
from orgdesk.org.models import Grant, ItemAccess, Role
from orgdesk.tests.give import EVERYONE, ORG, give, lend
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-04.1")]


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com")


@pytest.fixture
def omar(make_user):
    return make_user("omar@example.com")


@pytest.fixture
def project(workspace):
    """`project("WEB")`: a project with one item, `project.item`."""

    def make(identifier="WEB"):
        made = Project.objects.create(name=identifier, identifier=identifier, workspace=workspace, network=0)
        State.objects.create(name="Todo", project=made, default=True)
        made.item = Issue.objects.create(name="Item", project=made)
        made.place = {"project": made.id}
        return made

    return make


@pytest.fixture
def web(project):
    return project("WEB")


@pytest.fixture
def department(sara):
    with changes.change(sara) as ch:
        return departments.create(ch, code="IT", name_en="IT")


@pytest.mark.fr("FR-04.4")
class TestUnion:
    def test_of_everything_a_person_is_given(self, sara, omar, web, department):
        with changes.change(omar) as ch:
            group = groups.create(ch, name_en="Design")
            groups.add_member(ch, group, sara)
            departments.add_member(ch, department, sara)
        place = web.place
        assert access.permissions(sara.id, place) == set()
        ways = {
            "project.read": sara,
            "project.money.read": [{"kind": "group", "id": group.id}],
            "project.import": [{"kind": "department", "id": department.id}],
            "project.time.log": [EVERYONE],
        }
        given = {}
        for count, (key, who) in enumerate(ways.items(), 1):
            given[key] = give(who, [key], place)
            assert len(access.permissions(sara.id, place)) == count
        assert access.permissions(sara.id, place) == ways.keys()
        assert access.permissions(omar.id, place) == {"project.time.log"}

        with changes.change(omar) as ch:
            groups.remove_member(ch, group, sara)
            departments.remove_member(ch, department, sara)
        assert access.permissions(sara.id, place) == {"project.read", "project.time.log"}
        with changes.automatic():
            Grant.objects.filter(id=given["project.read"].id).update(revoked_at=timezone.now())
        assert access.permissions(sara.id, place) == {"project.time.log"}

    def test_the_same_permission_twice_stays_until_both_are_gone(self, sara, web):
        one, _ = give(sara, "viewer", web.place), give([EVERYONE], "viewer", web.place)
        with changes.automatic():
            Grant.objects.filter(id=one.id).update(revoked_at=timezone.now())
        assert access.can(sara.id, "project.read", web.place)


class TestNothing:
    """Whatever is unknown, gone or closed gives no access."""

    def test_for_someone_deactivated(self, sara, web):
        give(sara, "org_admin", ORG)
        give([EVERYONE], "project_manager", web.place)
        lend(sara, web.item.id)
        assert access.can_open(sara.id, web.item.id)
        sara.is_active = False
        sara.save()
        assert access.held(sara.id) == {}
        assert access.permissions(sara.id, ORG) == set()
        assert (access.tier(sara.id, web.id), access.places_with(sara.id, "project.read")) == (0, [])
        assert not access.can_open(sara.id, web.item.id)

    def test_for_nobody_and_for_bots(self, make_user, web):
        give([EVERYONE], "member", web.place)
        bot = make_user("bot@example.com", is_bot=True)
        for user_id in (None, uuid.uuid4(), bot.id):
            assert not access.can(user_id, "project.read", web.place)
            assert not access.can_open(user_id, web.item.id)

    def test_for_what_is_unknown(self, sara, web):
        give(sara, "project_manager", web.place)
        assert access.can(sara.id, "project.manage", {"project": str(web.id)})
        assert not access.can(sara.id, "project.unheard_of", web.place)
        assert not access.can(sara.id, None, web.place)
        for place in (
            {"project": uuid.uuid4()},
            {"department": web.id},
            {"project": True},
            {"project": None},
            {"planet": web.id},
            {"organization": False},
            {"organization": True, "project": web.id},
            {},
            None,
            "project",
        ):
            assert access.permissions(sara.id, place) == set(), place
        assert not access.can_open(sara.id, uuid.uuid4())
        assert not access.can_open(sara.id, None)
        assert access.tier(sara.id, uuid.uuid4()) == 0

    def test_for_a_permission_of_another_place(self, sara, web):
        """Also when a role says it holds one."""
        with changes.automatic():
            odd = Role.objects.create(
                name_en="Odd", place_type="project", tier=5, permissions=["org.access.manage", "gone", "project.read"]
            )
        give(sara, odd, web.place)
        assert access.permissions(sara.id, web.place) == {"project.read"}
        assert access.permissions(sara.id, ORG) == set()

    def test_in_a_deleted_project(self, sara, web):
        give(sara, "project_manager", web.place)
        lend(sara, web.item.id)
        Project.objects.filter(id=web.id).update(deleted_at=timezone.now())
        assert access.held(sara.id).keys() == {("organization", True)}, (
            "for emergency access, and it opens nothing here"
        )
        assert not access.can_open(sara.id, web.item.id)

    def test_for_a_deleted_item(self, sara, web):
        give(sara, "member", web.place)
        lend(sara, web.item.id)
        Issue.objects.filter(id=web.item.id).update(deleted_at=timezone.now())
        assert not access.can_open(sara.id, web.item.id)

    @pytest.mark.fr("FR-04.6")
    def test_in_the_queue_of_a_department(self, sara, workspace, department):
        """A project role gives no access to requests, and a department role none to projects."""
        department.refresh_from_db()
        queue = {"project": department.queue_project.id}
        request = Issue.objects.create(name="New laptop", project=department.queue_project)
        give(sara, "project_manager", queue)
        give(sara, "department_manager", {"department": department.id})
        assert access.permissions(sara.id, queue) == set()
        assert not access.can_open(sara.id, request.id)
        assert not places.exists(queue)


@pytest.mark.fr("FR-04.7")
def test_an_org_admin_reads_no_content(sara, web, department):
    give(sara, "org_admin", ORG)
    assert access.permissions(sara.id, ORG) == BUILTIN_ROLES["org_admin"].keys
    assert not access.can(sara.id, "project.read", web.place)
    assert not access.can(sara.id, "dept.requests.read_all", {"department": department.id})
    assert access.places_with(sara.id, "project.read") == []
    assert not access.can_open(sara.id, web.item.id)


@pytest.mark.fr("FR-04.2")
def test_the_highest_level_counts(sara, web, project):
    other = project("APP")
    assert access.tier(sara.id, web.id) == 0
    for role, tier in (("member", 15), ("viewer", 15), ("project_manager", 20)):
        give(sara, role, web.place)
        assert access.tier(sara.id, web.id) == tier
    assert access.tier(sara.id, str(web.id)) == 20
    assert access.tier(sara.id, other.id) == 0


def test_the_places_where_a_person_holds_a_permission(sara, web, project, department):
    app, there = project("APP"), {"department": department.id}
    give(sara, "viewer", web.place)
    give(sara, "member", app.place)
    give(sara, "resolver", there)
    give(sara, "org_admin", ORG)
    read = access.places_with(sara.id, "project.read")
    assert sorted(read, key=str) == sorted([web.place, app.place], key=str)
    assert access.places_with(sara.id, "project.items.write") == [app.place]
    assert access.places_with(sara.id, "dept.requests.resolve") == [there]
    assert access.places_with(sara.id, "org.roles.manage") == [ORG]
    assert access.places_with(sara.id, "project.money.read") == []


def test_everything_a_person_holds(sara, omar, web, project, department):
    assert access.everything(sara.id) == {"organization": set(), "departments": {}, "projects": {}}
    app = project("APP")
    give(sara, ["org.audit.read"], ORG)
    give(sara, "viewer", web.place)
    give(sara, ["project.import"], web.place)
    give([EVERYONE], "resolver", {"department": department.id})
    give(omar, "member", app.place)
    assert access.everything(sara.id) == {
        "organization": {"org.audit.read"},
        "departments": {department.id: {"dept.requests.resolve"}},
        "projects": {web.id: {"project.read", "project.import"}},
    }


@pytest.mark.fr("FR-04.13")
class TestItems:
    def test_are_opened_through_the_project_or_for_a_limited_time(self, sara, omar, web):
        item = web.item.id
        assert not access.can_open(sara.id, item)
        lend(sara, web.item.id, until=timedelta(seconds=-1))
        assert not access.can_open(sara.id, item), "it has expired"
        lend(sara, web.item.id)
        assert access.can_open(sara.id, item)
        assert not access.can_open(omar.id, item)
        assert not access.can(sara.id, "project.read", web.place), "one item is not the project"
        give(omar, "viewer", web.place)
        assert access.can_open(omar.id, str(item))

    def test_of_a_role_without_reading_stay_closed(self, sara, web):
        give(sara, ["project.money.read"], web.place)
        assert not access.can_open(sara.id, web.item.id)

    def test_of_a_mixed_list(self, sara, web, project):
        open_one, closed, lent = project("APP"), project("HR"), project("OPS")
        give(sara, "viewer", web.place)
        give(sara, "member", open_one.place)
        lend(sara, lent.item.id)
        second = Issue.objects.create(name="Second", project=lent)
        ids = [made.item.id for made in (web, open_one, closed, lent)] + [second.id, uuid.uuid4()]
        assert access.visible_issue_ids(sara.id, ids) == {web.item.id, open_one.item.id, lent.item.id}
        assert access.visible_issue_ids(sara.id, []) == set()


class TestCost:
    """The number of queries does not grow with the number of places, grants or items."""

    @pytest.fixture
    def busy(self, sara, project):
        made = [project(f"P{number}") for number in range(5)]
        for each in made:
            give(sara, "member", each.place)
            give([EVERYONE], "viewer", each.place)
        return made

    def test_of_one_answer(self, sara, busy, django_assert_num_queries):
        with django_assert_num_queries(2):
            assert access.can(sara.id, "project.read", busy[0].place)
        with django_assert_num_queries(2):
            assert len(access.places_with(sara.id, "project.read")) == 5
        with django_assert_num_queries(2):
            assert len(access.everything(sara.id)["projects"]) == 5
        # The roles are read for the projects and again for emergency access. In a request once is enough, as below.
        with django_assert_num_queries(5):
            assert len(access.visible_issue_ids(sara.id, [each.item.id for each in busy])) == 5

    def test_of_many_in_one_request(self, sara, busy, django_assert_num_queries):
        give(sara, "org_admin", ORG)
        set_current_request(RequestFactory().get("/"))
        try:
            with django_assert_num_queries(2):
                assert all(access.tier(sara.id, each.id) == 15 for each in busy)
            with django_assert_num_queries(1):
                assert len(access.visible_issue_ids(sara.id, [each.item.id for each in busy])) == 5
            with changes.change(sara) as ch:
                for each in Grant.objects.filter(project=busy[0]):
                    grants.revoke(ch, each)
                assert not access.can(sara.id, "project.read", busy[0].place), "a change counts inside itself"
            assert not access.can(sara.id, "project.read", busy[0].place), "and after it"
        finally:
            set_current_request(None)

    @pytest.mark.fr("FR-03.6")
    def test_nothing_is_kept_for_the_next_request(self, sara, web):
        try:
            set_current_request(RequestFactory().get("/"))
            given = give(sara, "viewer", web.place)
            assert access.can(sara.id, "project.read", web.place)
            with changes.automatic():
                Grant.objects.filter(id=given.id).update(revoked_at=timezone.now())
            set_current_request(RequestFactory().get("/"))
            assert not access.can(sara.id, "project.read", web.place)
        finally:
            set_current_request(None)


class TestPlaces:
    def test_are_read_from_a_body_or_an_address(self):
        id = uuid.uuid4()
        for value in ({"project": id}, {"project": str(id)}, f'{{"project": "{id}"}}'):
            assert places.parse(value) == {"project": id}
        assert places.parse('{"organization": true}') == ORG
        for value in (None, "", "project", "[]", [], {}, {"project": "x"}, {"team": id}, {"organization": 1}):
            with pytest.raises(Invalid):
                places.parse(value)

    def test_of_an_item(self, web, department):
        assert places.of_issue(web.item.id) == web.place
        assert places.of_issue(uuid.uuid4()) is None
        there = [web.place, ORG, {"department": department.id}]
        gone = [{"project": uuid.uuid4()}, {"department": web.id}]
        assert [places.exists(place) for place in there + gone] == [True] * 3 + [False] * 2


@pytest.mark.fr("FR-04.2")
class TestBuiltinRoles:
    def test_are_there_and_follow_the_catalogue(self):
        assert set(Role.objects.values_list("key", flat=True)) == BUILTIN_ROLES.keys()
        for key, (place_type, tier, keys) in BUILTIN_ROLES.items():
            role = roles.builtin(key)
            assert (role.place_type, role.tier, set(role.permissions)) == (place_type, tier, keys)
            assert role.is_builtin and role.name_en and role.name_ar
        before = roles.builtin("viewer").id
        with changes.automatic():
            Role.objects.filter(key="viewer").update(permissions=[], name_en="Old")
            Role.objects.filter(key="resolver").delete()
        roles.seed()
        assert (roles.builtin("viewer").id, roles.builtin("viewer").name_en) == (before, "Viewer")
        assert roles.builtin("viewer").permissions == ["project.read"]
        assert Role.objects.count() == len(BUILTIN_ROLES)

    @pytest.mark.django_db(transaction=True)
    def test_come_back_after_the_tables_are_emptied(self):
        call_command("flush", interactive=False, verbosity=0)
        assert roles.builtin("member").tier == 15

    def test_cannot_be_changed(self, sara):
        with changes.change(sara) as ch, pytest.raises(Conflict) as refused:
            roles.update_role(ch, roles.builtin("viewer"), permissions=["project.money.read"])
        assert refused.value.code == "builtin_role"


@pytest.mark.fr("FR-04.3")
class TestCustomRoles:
    @pytest.mark.parametrize(
        ("place_type", "tier", "chosen", "held"),
        [
            ("project", 5, ["project.money.read"], {"project.read", "project.money.read"}),
            ("project", 15, [], {"project.read", "project.items.write"}),
            (
                "project",
                20,
                ["project.read"],
                {"project.read", "project.items.write", "project.manage", "project.access.grant"},
            ),
            ("department", None, ["dept.members.manage"], {"dept.members.manage"}),
            ("organization", None, ["org.audit.read", "org.audit.read"], {"org.audit.read"}),
        ],
    )
    def test_hold_what_is_chosen_and_what_the_level_brings(self, sara, place_type, tier, chosen, held):
        give(sara, "org_admin", ORG)
        with changes.change(sara) as ch:
            role = roles.create_role(ch, place_type=place_type, tier=tier, permissions=chosen, name_en="Mine")
        assert set(Role.objects.get(id=role.id).permissions) == held
        assert AuditEntry.objects.get(action="role.created").after == {"permissions": sorted(held)}

    @pytest.mark.parametrize(
        ("place_type", "tier", "chosen", "code"),
        [
            ("project", 15, ["project.manage"], "wrong_permission"),
            ("project", 5, ["project.items.write"], "wrong_permission"),
            ("project", 20, ["org.access.manage"], "wrong_permission"),
            ("project", 20, ["dept.requests.read_all"], "wrong_permission"),
            ("department", None, ["project.read"], "wrong_permission"),
            ("organization", None, ["project.read"], "wrong_permission"),
            ("organization", None, ["org.unheard_of"], "wrong_permission"),
            ("project", None, ["project.read"], "invalid"),
            ("organization", 20, ["org.audit.read"], "invalid"),
            ("department", None, [], "invalid"),
        ],
    )
    def test_hold_nothing_else(self, sara, place_type, tier, chosen, code):
        with changes.change(sara) as ch, pytest.raises(Invalid) as refused:
            roles.create_role(ch, place_type=place_type, tier=tier, permissions=chosen, name_en="Mine")
        assert refused.value.code == code

    def test_change_the_access_of_everyone_who_has_them(self, sara, omar, web):
        with changes.change(sara) as ch:
            role = roles.create_role(ch, place_type="project", tier=20, permissions=["project.import"], name_en="Mine")
        assert ch.affected_users == set()
        give(omar, role, web.place)
        with changes.change(sara) as ch:
            roles.update_role(ch, role, name_ar="دور")
        assert ch.affected_users == set()
        assert access.tier(omar.id, web.id) == 20
        with changes.change(sara) as ch:
            roles.update_role(ch, role, tier=5)
        assert ch.affected_users == {omar.id}
        assert access.permissions(omar.id, web.place) == {"project.read", "project.import"}
        assert access.tier(omar.id, web.id) == 5
        entry = AuditEntry.objects.filter(action="role.changed").latest("id")
        assert "project.manage" in entry.before["permissions"] and "project.manage" not in entry.after["permissions"]


class TestGranting:
    def test_is_recorded_once_and_touches_the_people_concerned(self, sara, omar, web):
        give(sara, "project_manager", web.place)
        role = roles.builtin("viewer")
        with changes.change(sara, "She asked") as ch:
            them = audience.make([{"kind": "person", "id": omar.id}])
            given = [grants.grant(ch, role, them, web.place) for _ in range(2)]
        assert given[0] == given[1] and given[0].created_by == sara
        assert ch.affected_users == {omar.id}
        with changes.change(sara) as ch:
            grants.revoke(ch, given[0])
        assert ch.affected_users == {omar.id}
        assert not access.can(omar.id, "project.read", web.place)
        details = {
            "role_id": str(role.id),
            "audience_id": str(them.id),
            "place": {"project": str(web.id)},
            "permissions": ["project.read"],
        }
        created, revoked = AuditEntry.objects.filter(target_type="grant").order_by("id")
        assert (created.action, created.before, created.after) == ("grant.created", None, details)
        assert (revoked.action, revoked.before, revoked.after) == ("grant.revoked", details, None)
        assert (created.project_id, created.reason, created.target_id) == (web.id, "She asked", str(given[0].id))
        with changes.change(sara) as ch:
            assert grants.grant(ch, role, them, web.place) != given[0], "a new grant, so the log stays true"
        assert access.can(omar.id, "project.read", web.place)

    @pytest.mark.parametrize(
        ("role", "where", "may"),
        [
            (None, None, set()),
            ("member", "project", set()),
            ("project_manager", "project", {"project"}),
            ("resolver", "department", set()),
            ("department_manager", "department", {"department"}),
            ("org_admin", "organization", {"project", "other project", "department", "organization"}),
        ],
    )
    def test_needs_a_permission_there(self, sara, omar, web, project, department, role, where, may):
        there = {
            "project": web.place,
            "other project": project("APP").place,
            "department": {"department": department.id},
            "organization": ORG,
        }
        if role:
            give(sara, role, there[where])
        roles_for = {"department": "resolver", "organization": "org_admin"}
        done = set()
        for name, place in there.items():
            role_there = roles_for.get(name, "viewer")
            held_by_omar = give(omar, role_there, place)
            with changes.change(sara) as ch:
                # To Omar again and not to everyone, so that Sara gains nothing on the way.
                them = audience.make([{"kind": "person", "id": omar.id}])
                try:
                    grants.grant(ch, roles.builtin(role_there), them, place)
                    grants.revoke(ch, held_by_omar)
                    done.add(name)
                except Refused:
                    with pytest.raises(Refused):
                        grants.revoke(ch, held_by_omar)
        assert done == may

    def test_gives_a_role_only_where_it_belongs(self, sara, omar, web):
        give(sara, "org_admin", ORG)
        with changes.change(sara) as ch:
            them = audience.make([{"kind": "person", "id": omar.id}])
            for role, place in (("org_admin", web.place), ("project_manager", ORG), ("resolver", web.place)):
                with pytest.raises(Invalid) as refused:
                    grants.grant(ch, roles.builtin(role), them, place)
                assert refused.value.code == "wrong_place"
        assert access.held(omar.id) == {}


def test_what_the_database_refuses(sara, web, department):
    with changes.automatic():
        them = audience.make([EVERYONE])
        for values in (
            {"place_type": "project"},
            {"place_type": "organization", "project": web},
            {"place_type": "department", "project": web, "department": department},
            {"place_type": "team"},
        ):
            with pytest.raises(IntegrityError), transaction.atomic():
                Grant.objects.create(role=roles.builtin("member"), audience=them, **values)
        for values in (
            {"place_type": "project"},
            {"place_type": "project", "tier": 10},
            {"place_type": "organization", "tier": 20},
            {"place_type": "team"},
            {"place_type": "organization", "key": "mine"},
            {"place_type": "organization", "is_builtin": True},
            {"place_type": "organization", "name_en": ""},
        ):
            with pytest.raises(IntegrityError), transaction.atomic():
                Role.objects.create(**{"name_en": "x", "permissions": [], **values})
    with pytest.raises(RuntimeError, match="changes.change"):
        ItemAccess.objects.create(issue=web.item, user=sara, reason="x", expires_at=timezone.now())


def test_other_apps_ask_the_same_functions():
    assert (hooks._hooks["can"], hooks._hooks["can_open"]) == (access.can, access.can_open)
