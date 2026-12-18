# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from django.utils import timezone

from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.errors import Conflict, Invalid
from orgdesk.org import access, audience, changes, departments, grants, people, roles, teams
from orgdesk.org.access import managers, reach
from orgdesk.org.access.reach import Part
from orgdesk.org.models import Audience, Department, Grant, Role, Team
from orgdesk.tests.give import EVERYONE, ORG, give
from plane.db.models import Notification, Project

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-04.12")]


@pytest.fixture
def omar(make_user):
    """An org admin, who makes every change here."""
    omar = make_user("omar@example.com", display_name="Omar")
    give(omar, "org_admin", ORG)
    return omar


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com", display_name="Sara", language="ar")


@pytest.fixture
def web(workspace, sara):
    """Sara manages this project."""
    made = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    made.place = {"project": made.id}
    give(sara, "project_manager", made.place)
    return made


@pytest.fixture
def it(workspace, sara):
    """Sara manages this department."""
    with changes.automatic():
        made = Department.objects.create(code="IT", name_en="IT", name_ar="تقنية المعلومات")
    give(sara, "department_manager", {"department": made.id})
    return made


@pytest.fixture
def team():
    with changes.automatic():
        return Team.objects.create(name_en="Design")


def only(person):
    return audience.make([{"kind": "person", "id": person.id}])


def refused(actor, write):
    """What the change would give the actor, as the screen gets it."""
    with pytest.raises(Invalid) as error, changes.change(actor, "  ") as ch:
        write(ch)
    assert error.value.code == "reason_required"
    return error.value.details["grows"]


def accepted(actor, write):
    with changes.change(actor, "Needed for the launch") as ch:
        write(ch)
    entry = AuditEntry.objects.get(action="access.self_granted")
    assert (entry.actor_id, entry.target_id, entry.reason) == (actor.id, str(actor.id), "Needed for the launch")
    return entry.after["grows"]


def told():
    rows = Notification.objects.filter(data__od__kind="access.self_granted").order_by("title")
    return [(row.receiver.display_name, row.title) for row in rows]


class TestEachSet:
    """Refused without a reason and nothing is saved, recorded and told with one."""

    def test_a_role_in_a_project(self, omar, web):
        def write(ch):
            grants.grant(ch, roles.builtin("viewer"), only(omar), web.place)

        line = {"kind": "permissions", "place": web.place, "permissions": ["project.read"], "label": None}
        assert refused(omar, write) == [line], "they are not in the project, so its name is not told"
        assert not access.can(omar.id, "project.read", web.place)
        assert not AuditEntry.objects.exists()
        assert told() == []

        recorded = {"kind": "permissions", "place": {"project": str(web.id)}, "permissions": ["project.read"]}
        assert accepted(omar, write) == [recorded]
        assert access.can(omar.id, "project.read", web.place)
        assert told() == [("Sara", "حصول Omar على وصول إلى Website")]
        notice = Notification.objects.get()
        assert notice.project == web
        assert "Needed for the launch" in notice.data["od"]["text"]

    def test_a_team_that_holds_a_role(self, omar, sara, web, it, team):
        give([{"kind": "team", "id": team.id}], "member", web.place)

        def write(ch):
            teams.add_member(ch, team, omar)

        joined = {"kind": "team", "id": team.id, "label": "Design"}
        gained = {
            "kind": "permissions",
            "place": web.place,
            "permissions": ["project.items.write", "project.read", "project.time.log"],
            "label": None,
        }
        assert refused(omar, write) == [gained, joined]
        assert not team.members.exists()
        accepted(omar, write)
        assert told() == [("Sara", "حصول Omar على وصول إلى Website")]

    def test_a_team_that_gives_nothing(self, omar, web, team):
        def write(ch):
            teams.add_member(ch, team, omar)

        assert refused(omar, write) == [{"kind": "team", "id": team.id, "label": "Design"}]
        assert accepted(omar, write) == [{"kind": "team", "id": str(team.id)}]
        assert told() == []

    def test_a_team_that_gives_what_they_have_already(self, omar, web, team):
        """The managers are told too: it stays when the older access is taken back."""
        give([{"kind": "team", "id": team.id}], "viewer", web.place)
        give(omar, "member", web.place)
        assert accepted(omar, lambda ch: teams.add_member(ch, team, omar)) == [{"kind": "team", "id": str(team.id)}]
        assert told() == [("Sara", "حصول Omar على وصول إلى Website")]

    def test_a_department(self, omar, it):
        def write(ch):
            departments.add_member(ch, it, omar)

        assert refused(omar, write) == [{"kind": "department", "id": it.id, "label": "IT"}]
        accepted(omar, write)
        assert told() == [("Sara", "حصول Omar على وصول إلى تقنية المعلومات")]

    def test_a_person_to_manage(self, omar, sara, workspace):
        def write(ch):
            people.set_manager(ch, sara.od_person, omar)

        assert refused(omar, write) == [{"kind": "manages", "id": sara.id, "label": "Sara"}]
        sara.od_person.refresh_from_db()
        assert sara.od_person.manager is None
        accepted(omar, write)
        assert told() == [("Sara", "مديرك المباشر الآن: Omar")]

    def test_a_permission_in_a_role_they_hold(self, omar, web):
        with changes.change(omar) as ch:
            role = roles.create_role(ch, place_type="project", tier=5, name_en="Auditor")
        give(omar, role, web.place)

        def write(ch):
            roles.update_role(ch, Role.objects.get(id=role.id), permissions=["project.money.read"])

        [line] = refused(omar, write)
        assert line == {
            "kind": "permissions",
            "place": web.place,
            "permissions": ["project.money.read"],
            "label": "Website",
        }
        accepted(omar, write)
        assert told() == [("Sara", "حصول Omar على وصول إلى Website")]

    def test_one_that_is_registered_later(self, omar, sara, it, monkeypatch):
        """Stand-ins come in M3, and so do the lists of request types."""
        stands_in, listed = set(), set()
        monkeypatch.setattr(reach, "_providers", dict(reach._providers))
        assert reach.reach(omar.id)["stand_ins"] == set()
        reach.register_provider("stand_ins", lambda user_id: set(stands_in))
        reach.register_provider("lists", lambda user_id: set(listed))
        with pytest.raises(ValueError):
            reach.register_provider("lists", lambda user_id: set())
        there = ("department", it.id)
        assert refused(omar, lambda ch: stands_in.add(Part("stand_ins", sara.id))) == [
            {"kind": "stand_ins", "id": sara.id, "label": "Sara"}
        ]
        line = {"kind": "resolver_of", "id": "x", "place": {"department": it.id}, "label": "IT"}
        assert refused(omar, lambda ch: listed.add(Part("resolver_of", "x", there))) == [line]
        assert told() == []


class TestNoReason:
    def test_is_needed_for_someone_else(self, omar, sara, web, it, team, make_user):
        lina = make_user("lina@example.com")
        give([{"kind": "team", "id": team.id}], "member", web.place)
        with changes.change(omar) as ch:
            grants.grant(ch, roles.builtin("project_manager"), only(lina), web.place)
            teams.add_member(ch, team, lina)
            departments.add_member(ch, it, lina)
            people.set_manager(ch, lina.od_person, sara)
        assert not AuditEntry.objects.filter(action="access.self_granted").exists()
        assert told() == []

    def test_is_needed_to_get_less_or_the_same(self, omar, web, team):
        own = give(omar, "project_manager", web.place)
        with changes.automatic():
            team.members.create(user=omar)
        with changes.change(omar) as ch:
            grants.revoke(ch, own)
            grants.grant(ch, roles.builtin("member"), only(omar), web.place)
            teams.remove_member(ch, team, omar)
            teams.add_member(ch, team, omar)
        assert access.tier(omar.id, web.id) == 15

    def test_is_needed_by_whoever_creates_a_project(self, omar, workspace):
        with changes.change(omar) as ch:
            new = Project.objects.create(name="New", identifier="NEW", workspace=workspace, network=0)
            grants.give(ch, roles.builtin("project_manager"), only(omar), {"project": new.id})
        assert access.tier(omar.id, new.id) == 20

    def test_is_needed_by_the_system(self, omar, web):
        with changes.change(None) as ch:
            grants.give(ch, roles.builtin("viewer"), audience.make([EVERYONE]), web.place)
        assert not AuditEntry.objects.filter(action="access.self_granted").exists()


def test_by_name_is_more_than_through_a_team(omar, web, team):
    """Otherwise the access would stay, unseen, when they leave the team."""
    give([{"kind": "team", "id": team.id}], "viewer", web.place)
    with changes.automatic():
        team.members.create(user=omar)
    [line] = refused(omar, lambda ch: grants.grant(ch, roles.builtin("viewer"), only(omar), web.place))
    assert (line["permissions"], line["label"]) == (["project.read"], "Website")


def test_everyone_includes_the_person_who_says_it(omar, web):
    def write(ch):
        grants.grant(ch, roles.builtin("viewer"), audience.make([EVERYONE]), web.place)

    assert [line["kind"] for line in refused(omar, write)] == ["permissions"]


def test_every_use_of_an_audience_is_known():
    """A new table that points to an audience or a team gives people something, and it uses the team. Register it with
    `reach.register_provider` and `usage.register_source`, then add it here."""
    uses = {relation.related_model.__name__ for model in (Audience, Team) for relation in model._meta.related_objects}
    # Invite links and requests to join give nobody anything, and go with their team.
    assert uses == {"AudienceEntry", "Grant", "TeamMember", "RequestType", "TeamLink", "TeamJoin"}


@pytest.mark.fr("FR-03.3")
class TestWhoRemains:
    def test_managers_are_found_through_any_audience(self, omar, sara, it, web, team, make_user):
        assert managers.department_managers(it.id) == {sara.id}
        assert managers.project_managers(web.id) == {sara.id}
        lina, gone = make_user("lina@example.com"), make_user("gone@example.com", is_active=False)
        with changes.automatic():
            for person in (lina, gone):
                team.members.create(user=person)
        through_team = [{"kind": "team", "id": team.id}]
        give(through_team, "department_manager", {"department": it.id})
        give(through_team, ["project.manage"], web.place)
        give(omar, "resolver", {"department": it.id})
        give(omar, "member", web.place)
        assert managers.department_managers(it.id) == {sara.id, lina.id}
        assert managers.project_managers(web.id) == {sara.id, lina.id}

    def test_the_last_manager_stays_whatever_the_change(self, omar, make_user, team):
        """Through a grant, a team, the department itself, or an account that is switched off."""
        with changes.automatic():
            made = {code: Department.objects.create(code=code, name_en=code) for code in ("AA", "BB", "CC", "DD")}
            people_of = {code: make_user(f"{code}@example.com") for code in made}
            team.members.create(user=people_of["BB"])
            made["CC"].members.create(user=people_of["CC"])
        whom = {
            "AA": people_of["AA"],
            "BB": [{"kind": "team", "id": team.id}],
            "CC": [{"kind": "department", "id": made["CC"].id}],
            "DD": people_of["DD"],
        }
        given = {code: give(whom[code], "department_manager", {"department": made[code].id}) for code in made}

        def switch_off(ch):
            people_of["DD"].is_active = False
            people_of["DD"].save()

        ways = {
            "AA": lambda ch: grants.revoke(ch, Grant.objects.get(id=given["AA"].id)),
            "BB": lambda ch: teams.remove_member(ch, team, people_of["BB"]),
            "CC": lambda ch: departments.remove_member(ch, made["CC"], people_of["CC"]),
            "DD": switch_off,
        }
        for code, write in ways.items():
            with pytest.raises(Conflict) as error, changes.change(omar) as ch:
                write(ch)
            assert error.value.code == "last_manager"
            assert error.value.details == {"department": str(made[code].id)}
            assert managers.department_managers(made[code].id) == {people_of[code].id}

    def test_a_manager_can_be_replaced(self, omar, sara, it, make_user):
        lina = make_user("lina@example.com")
        there = {"department": it.id}
        with changes.change(omar) as ch:
            grants.revoke(ch, Grant.objects.get(department=it))
            with pytest.raises(Conflict):
                managers.ensure_manager_remains(ch, it)
            grants.grant(ch, roles.builtin("department_manager"), only(lina), there)
            managers.ensure_manager_remains(ch, it)
        assert managers.department_managers(it.id) == {lina.id}

    def test_a_department_that_had_no_manager_may_stay_without(self, omar, sara):
        with changes.change(omar) as ch:
            made = departments.create(ch, code="HR", name_en="HR")
            departments.add_member(ch, made, sara)
        with changes.change(omar) as ch:
            departments.remove_member(ch, made, sara)

    @pytest.mark.fr("FR-02.6")
    def test_the_last_org_admin_stays(self, omar, sara):
        custom = give(sara, ["org.access.manage"], ORG)
        with changes.change(omar) as ch:
            grants.revoke(ch, Grant.objects.get(role__key="org_admin"))

        def switch_off(ch):
            sara.is_active = False
            sara.save()

        for write in (
            lambda ch: grants.revoke(ch, custom),
            lambda ch: roles.update_role(ch, custom.role, permissions=["org.audit.read"]),
            switch_off,
        ):
            with pytest.raises(Conflict) as error, changes.change(sara) as ch:
                write(ch)
            assert error.value.code == "last_org_admin"
            assert access.holders("org.access.manage", ORG) == {sara.id}

    def test_an_organization_without_an_org_admin_can_be_changed(self, sara):
        with changes.change(sara) as ch:
            teams.create(ch, name_en="x")


def test_a_grant_that_was_taken_back_gives_no_reach(omar, web):
    given = give(omar, "viewer", web.place)
    there = ("project", web.id)
    assert Part("permissions", "project.read", there) in reach.reach(omar.id)["permissions"]
    with changes.automatic():
        Grant.objects.filter(id=given.id).update(revoked_at=timezone.now())
    assert not any(part.place == there for parts in reach.reach(omar.id).values() for part in parts)
