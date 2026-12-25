# SPDX-License-Identifier: AGPL-3.0-only

"""Who is asked at a step, and that nobody decides on their own request."""

import pytest

from projectzero.org import changes, people, teams
from projectzero.org.models import Person, Team
from projectzero.req import approvers
from projectzero.tests.desk import (  # noqa: F401
    DEPARTMENT_MANAGER,
    REQUESTERS_MANAGER,
    as_if,
    desk,
    person,
    step,
    write,
)
from projectzero.tests.give import ORG, give, take
from plane.db.models import User

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("approvals")]


@pytest.fixture
def staff(desk, make_user):  # noqa: F811
    """Everyone by name. Lina manages Sara, who asks, and Huda manages Lina. Adam is the org admin."""
    found = {"Mona": desk.mona, "Omar": desk.omar, "Sara": desk.sara}
    for name in ("Lina", "Huda", "Adam"):
        found[name] = make_user(f"{name.lower()}@example.com", display_name=name)
    found["admin"] = give(found["Adam"], "admin", ORG)
    manage(found["Sara"], found["Lina"])
    manage(found["Lina"], found["Huda"])
    return found


@pytest.fixture
def request_(desk):  # noqa: F811
    return write(desk.sara, desk.laptop)


def manage(user, manager):
    with changes.automatic():
        Person.objects.filter(user=user).update(manager=manager)


def leave(*users):
    User.objects.filter(id__in=[user.id for user in users]).update(is_active=False)


def a_team(desk, *members):  # noqa: F811
    with changes.change(desk.it.queue_project.created_by, "test") as ch:
        made = teams.create(ch, name_en=f"Approvers {Team.objects.count() + 1}")
        for member in members:
            teams.add_member(ch, made, member)
    return {"kind": "team", "id": str(made.id)}


def asked(request, *lines, rule="all"):
    """The names, and whether the step is flagged and blocked."""
    found = approvers.resolve(step("one", *lines, rule=rule), request)
    names = User.objects.filter(id__in=found.people).order_by("display_name").values_list("display_name", flat=True)
    assert not found.people.keys() & {request.requester_id, request.submitted_by_id}
    return list(names), found.flagged, found.blocked


def chosen(*names):
    return list(names), False, False


def test_people_teams_and_roles(desk, staff, request_):  # noqa: F811
    assert asked(request_, person(desk.omar)) == chosen("Omar")
    assert asked(request_, a_team(desk, staff["Huda"], desk.omar)) == chosen("Huda", "Omar")
    assert asked(request_, REQUESTERS_MANAGER) == chosen("Lina")
    assert asked(request_, DEPARTMENT_MANAGER) == chosen("Mona")
    everyone = [a_team(desk, staff["Huda"]), person(desk.omar), REQUESTERS_MANAGER, DEPARTMENT_MANAGER]
    assert asked(request_, *everyone) == chosen("Huda", "Lina", "Mona", "Omar")


def test_one_person_reached_twice_is_asked_once(desk, staff, request_):  # noqa: F811
    """And every line that leads to them is kept."""
    team = a_team(desk, staff["Lina"])
    found = approvers.resolve(
        step("one", person(staff["Lina"]), team, REQUESTERS_MANAGER, REQUESTERS_MANAGER), request_
    )
    assert found == ({staff["Lina"].id: [person(staff["Lina"]), team, REQUESTERS_MANAGER]}, False, False)


@pytest.mark.feature("approvals")
class TestOwnRequest:
    def test_named_their_manager_decides(self, desk, staff, request_):  # noqa: F811
        found = approvers.resolve(step("one", person(desk.sara)), request_)
        assert found.people == {staff["Lina"].id: [{**person(desk.sara), "instead_of": str(desk.sara.id)}]}

    def test_through_a_role_their_manager_decides(self, desk, staff, make_user):  # noqa: F811
        """Mona asks her own department, which Omar manages with her since today."""
        manage(desk.mona, staff["Huda"])
        mine = write(desk.mona, desk.laptop)
        assert asked(mine, DEPARTMENT_MANAGER) == chosen("Huda")
        give(desk.omar, "manager", {"department": desk.it.id})
        assert asked(mine, DEPARTMENT_MANAGER) == chosen("Huda", "Omar")

    def test_in_a_team_the_others_decide(self, desk, staff, request_):  # noqa: F811
        assert asked(request_, a_team(desk, desk.sara, desk.omar)) == chosen("Omar")

    def test_alone_in_a_team_their_manager_decides(self, desk, staff, request_):  # noqa: F811
        team = a_team(desk, desk.sara)
        assert asked(request_, team) == chosen("Lina")
        gone = a_team(desk, desk.sara, staff["Huda"])
        leave(staff["Huda"])
        assert asked(request_, gone) == chosen("Lina"), "whoever left is not one of the others"

    def test_sent_for_somebody_neither_decides(self, desk, staff, request_):  # noqa: F811
        """Lina sends for Sara, whose manager she is. So Huda decides in her place."""
        for_sara = as_if(request_, submitted_by=staff["Lina"])
        assert asked(for_sara, REQUESTERS_MANAGER) == chosen("Huda")
        assert asked(for_sara, person(staff["Lina"]), person(desk.sara)) == chosen("Huda")
        assert asked(for_sara, a_team(desk, desk.sara, staff["Lina"], desk.omar)) == chosen("Omar")

    def test_whatever_else_they_are(self, desk, staff, request_):  # noqa: F811
        """As the only manager of the department and the only org admin, with a manager who is the other one."""
        give(desk.sara, "manager", {"department": desk.it.id})
        give(desk.sara, "admin", ORG)
        leave(desk.mona, staff["Adam"], staff["Lina"])
        assert asked(request_, person(desk.sara), DEPARTMENT_MANAGER, a_team(desk, desk.sara)) == ([], False, True)


@pytest.mark.feature("approvals")
class TestNobodyLeft:
    def test_the_managers_of_the_department_are_asked(self, desk, staff, request_):  # noqa: F811
        leave(desk.omar)
        assert asked(request_, person(desk.omar)) == (["Mona"], True, False)
        assert asked(request_, person(desk.omar), person(staff["Huda"])) == chosen("Huda"), "one is enough"
        assert asked(request_, {"kind": "team", "id": str(desk.it.id)}) == (["Mona"], True, False), "it is gone"
        manage(desk.sara, None)
        assert asked(request_, REQUESTERS_MANAGER) == (["Mona"], True, False)
        assert asked(request_, person(desk.sara)) == (["Mona"], True, False), "she has no manager"

    def test_then_the_org_admins(self, desk, staff, request_):  # noqa: F811
        leave(desk.omar, desk.mona)
        found = approvers.resolve(step("one", person(desk.omar), DEPARTMENT_MANAGER), request_)
        assert found == ({staff["Adam"].id: [{"kind": "fallback", "role": "org_admin"}]}, True, False)

    def test_a_manager_who_asks_is_passed_over(self, desk, staff):  # noqa: F811
        mine = write(desk.mona, desk.laptop)
        assert asked(mine, DEPARTMENT_MANAGER) == (["Adam"], True, False)

    def test_nobody_at_all_blocks_it(self, desk, staff, request_):  # noqa: F811
        leave(desk.omar, desk.mona)
        take(staff["admin"])
        assert asked(request_, person(desk.omar)) == ([], False, True)
        assert asked(request_) == ([], False, True), "a step without approvers is never passed"


def test_settle_keeps_those_who_can_still_decide(desk, staff, request_):  # noqa: F811
    """For a step that starts later. Who was worked out stays after leaving the team or the role."""
    line = {"kind": "team", "id": "x"}
    both = [(desk.omar.id, line), (staff["Huda"].id, line)]
    assert approvers.settle(both, request_).people.keys() == {desk.omar.id, staff["Huda"].id}
    leave(desk.omar)
    assert approvers.settle(both, request_) == ({staff["Huda"].id: [line]}, False, False)
    leave(staff["Huda"])
    assert approvers.settle(both, request_).flagged
    assert approvers.settle([(None, line)], request_).flagged, "the account was deleted"


def test_the_manager_of_a_person_comes_from_people(desk, staff):  # noqa: F811
    """The same column that the people page writes."""
    with changes.change(desk.mona, "test") as ch:
        people.set_manager(ch, Person.objects.get(user=desk.sara), staff["Huda"])
    assert asked(write(desk.sara, desk.laptop), REQUESTERS_MANAGER) == chosen("Huda")
