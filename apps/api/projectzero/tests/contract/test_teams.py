# SPDX-License-Identifier: AGPL-3.0-only

"""Who may do what with a team. What a team is besides is in `test_teams_departments.py`."""

import uuid
from types import SimpleNamespace

import pytest
from django.db.models import ProtectedError
from django.test import RequestFactory

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import not_found_response
from projectzero.org import access, changes, departments, roles, teams
from projectzero.org.models import Department, Team, TeamMember
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("departments")]

ALL, READS, MEMBER_CHANGES, EDITS = (
    "all",
    {"read", "read members"},
    {"add", "remove", "lead"},
    {"edit", "use", "delete"},
)


@pytest.fixture
def org(workspace, make_user):
    """Networks is a team of IT, which Mona manages. Omar leads it and Lina is in it. Payroll is one of HR, with Huda
    as its lead, and Safety one of the organization. Adam is the org admin, Rami manages HR, and Dana has nothing."""
    people = {
        name: make_user(f"{name.lower()}@example.com", display_name=name)
        for name in ("Adam", "Mona", "Rami", "Omar", "Lina", "Huda", "Dana")
    }
    with changes.change(workspace.owner) as ch:
        it, hr = (departments.create(ch, code=code, name_en=code) for code in ("IT", "HR"))
        networks, payroll = (
            teams.create(ch, name_en="Networks", department=it),
            teams.create(ch, name_en="Payroll", department=hr),
        )
        safety = teams.create(ch, name_en="Safety")
        for team, name, is_lead in (
            (networks, "Omar", True),
            (networks, "Lina", False),
            (payroll, "Huda", True),
            (payroll, "Omar", False),
        ):
            teams.add_member(ch, team, people[name])
            teams.set_lead(ch, team, people[name], is_lead)
    give(people["Adam"], "admin", ORG)
    give(people["Mona"], "manager", {"department": it.id})
    give(people["Rami"], "manager", {"department": hr.id})
    return SimpleNamespace(it=it, hr=hr, networks=networks, payroll=payroll, safety=safety, **people)


@pytest.fixture
def web(workspace):
    return {"project": Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0).id}


def labels(response):
    assert response.status_code == 200, response.content
    return [row["name"]["label"] for row in response.json()["results"]]


def leads(team):
    return set(team.members.filter(is_lead=True).values_list("user__display_name", flat=True))


def members(team):
    return set(team.members.values_list("user__display_name", flat=True))


def answers(org, user, team):
    """What each call about a team answers to this person, as {what it does: status}."""
    call, address, dana = caller(user), f"teams/{team.id}/", {"person": str(org.Dana.id)}
    return {
        "read": call("GET", address).status_code,
        "read members": call("GET", f"{address}members/").status_code,
        "add": call("POST", f"{address}members/", dana).status_code,
        "lead": call("PATCH", f"{address}members/", dana | {"is_lead": True}).status_code,
        "remove": call("DELETE", f"{address}members/", dana).status_code,
        "edit": call("PATCH", address, {"name": {"en": "Renamed"}}).status_code,
        "use": call("GET", f"{address}usage/").status_code,
        "delete": call("DELETE", address).status_code,
    }


@pytest.mark.parametrize(
    ("name", "team", "may"),
    [
        ("Adam", "networks", ALL),
        ("Adam", "safety", ALL),
        ("Mona", "networks", ALL),
        ("Mona", "payroll", None),
        ("Mona", "safety", None),
        ("Omar", "networks", READS | MEMBER_CHANGES),
        ("Omar", "payroll", READS),
        ("Omar", "safety", None),
        ("Lina", "networks", READS),
        ("Lina", "payroll", None),
        ("Huda", "networks", None),
        ("Dana", "networks", None),
    ],
)
def test_who_may_do_what(org, name, team, may):
    """An org admin and the manager of its department everything, a lead the members, a member reads. Nobody else learns
    that the team exists."""
    shown = answers(org, getattr(org, name), getattr(org, team))
    if may is None:
        assert set(shown.values()) == {404}
    else:
        allowed = {what for what, status in shown.items() if status in (200, 204)}
        assert allowed == (set(shown) if may == ALL else may)
        assert {status for what, status in shown.items() if what not in allowed} <= {403}


def test_a_closed_team_looks_like_none(org):
    nothing = not_found_response(RequestFactory().get("/")).content
    body = {"person": str(org.Dana.id), "is_lead": True, "name": {"en": "x"}}
    for team_id in (org.payroll.id, uuid.uuid4()):
        for method, path in (
            ("GET", ""),
            ("PATCH", ""),
            ("DELETE", ""),
            ("GET", "usage/"),
            *((method, "members/") for method in ("GET", "POST", "PATCH", "DELETE")),
        ):
            response = caller(org.Mona)(method, f"teams/{team_id}/{path}", body)
            assert (response.status_code, response.content) == (404, nothing)


class TestList:
    def test_shows_those_one_is_in_leads_or_manages(self, org):
        found = {name: labels(caller(getattr(org, name))("GET", "teams/")) for name in ("Adam", "Mona", "Omar", "Dana")}
        assert found == {
            "Adam": ["Networks", "Payroll", "Safety"],
            "Mona": ["Networks"],
            "Omar": ["Networks", "Payroll"],
            "Dana": [],
        }

    def test_names_the_leads(self, org):
        rows = caller(org.Adam)("GET", "teams/").json()["results"]
        assert {row["name"]["label"]: row["leads"] for row in rows} == {
            "Networks": [{"id": str(org.Omar.id), "display_name": "Omar"}],
            "Payroll": [{"id": str(org.Huda.id), "display_name": "Huda"}],
            "Safety": [],
        }

    def test_of_ones_own_says_which_one_leads(self, org):
        rows = caller(org.Omar)("GET", "me/teams/").json()["results"]
        assert [(row["name"]["label"], row["is_lead"], row["member_count"]) for row in rows] == [
            ("Networks", True, 2),
            ("Payroll", False, 2),
        ]
        assert rows[0]["department"] == {
            "id": str(org.it.id),
            "name": {"en": "IT", "ar": "", "label": "IT"},
            "code": "IT",
        }
        assert caller(org.Mona)("GET", "me/teams/").json() == {"results": []}, "she manages teams and is in none"


class TestCreate:
    def test_in_ones_own_department(self, org):
        call = caller(org.Mona)
        made = call("POST", "teams/", {"name": {"en": "Service desk"}, "department": str(org.it.id)})
        assert (made.status_code, made.json()["department"]["code"]) == (201, "IT")
        before = Team.objects.count()
        for department in (org.hr.id, uuid.uuid4(), None):
            body = {"name": {"en": "Elsewhere"}, "department": department and str(department)}
            assert refusal(call("POST", "teams/", body)) == (403, "forbidden")
        assert refusal(call("POST", "teams/", {"name": {"en": "Elsewhere"}})) == (403, "forbidden")
        assert Team.objects.count() == before

    def test_anywhere_by_an_org_admin(self, org):
        call = caller(org.Adam)
        for department in (None, str(org.hr.id)):
            body = {"name": {"en": "New"}, "department": department}
            assert call("POST", "teams/", body).status_code == 201
        assert call("POST", "teams/", {"name": {"en": "x"}, "department": str(uuid.uuid4())}).status_code == 404

    def test_is_not_for_a_lead(self, org):
        for department in (str(org.it.id), None):
            body = {"name": {"en": "Mine"}, "department": department}
            assert refusal(caller(org.Omar)("POST", "teams/", body)) == (403, "forbidden")


class TestMove:
    def test_needs_the_right_in_both_departments(self, org):
        address = f"teams/{org.networks.id}/"
        for department in (org.hr.id, uuid.uuid4(), None):
            moved = caller(org.Mona)("PATCH", address, {"department": department and str(department)})
            assert refusal(moved) == (403, "forbidden")
        give(org.Mona, ["dept.members.manage"], {"department": org.hr.id})
        moved = caller(org.Mona)("PATCH", address, {"department": str(org.hr.id)})
        assert (moved.status_code, moved.json()["department"]["code"]) == (200, "HR")
        assert (members(org.networks), leads(org.networks)) == ({"Omar", "Lina"}, {"Omar"})
        entry = AuditEntry.objects.latest("id")
        assert (entry.action, entry.before, entry.after, entry.department_id) == (
            "team.moved",
            {"department": str(org.it.id)},
            {"department": str(org.hr.id)},
            org.hr.id,
        )

    def test_to_the_organization_is_for_org_admins(self, org):
        moved = caller(org.Adam)("PATCH", f"teams/{org.networks.id}/", {"department": None})
        assert (moved.status_code, moved.json()["department"]) == (200, None)
        assert answers(org, org.Mona, org.networks)["read"] == 404, "she does not manage it any more"

    def test_and_a_new_name_are_one_change(self, org):
        """Payroll is taken in HR, the new name is not."""
        with changes.change(org.Adam) as ch:
            twin = teams.create(ch, name_en="Payroll")
        call, address = caller(org.Adam), f"teams/{twin.id}/"
        assert refusal(call("PATCH", address, {"department": str(org.hr.id)})) == (409, "name_taken")
        body = {"department": str(org.hr.id), "name": {"en": "Salaries"}}
        assert call("PATCH", address, body).status_code == 200
        assert call("PATCH", address, {}).status_code == 200
        actions = AuditEntry.objects.filter(target_id=str(twin.id)).order_by("id").values_list("action", flat=True)
        assert list(actions) == ["team.created", "team.renamed", "team.moved"]


class TestName:
    def test_is_free_for_one_team_of_each_owner(self, org):
        call = caller(org.Adam)

        def create(name, department):
            return call("POST", "teams/", {"name": name, "department": department and str(department.id)})

        taken = create({"en": "networks", "ar": "الشبكات"}, org.it)
        assert refusal(taken) == (409, "name_taken")
        assert taken.json()["message"] == "Another team already has the name networks. Choose a different one."
        assert create({"en": "Networks", "ar": "الشبكات"}, org.hr).status_code == 201
        assert create({"en": "Networks"}, None).status_code == 201
        assert create({"en": "Safety"}, None).status_code == 409
        assert create({"ar": "الشبكات"}, org.it).status_code == 201
        assert create({"en": "Other", "ar": "الشبكات"}, org.it).status_code == 409, "in each language"
        assert create({"en": "Other"}, org.it).status_code == 201, "no name in Arabic is none that is taken"

    def test_stays_when_it_is_saved_again(self, org):
        address = f"teams/{org.networks.id}/"
        assert caller(org.Mona)("PATCH", address, {"name": {"en": "Networks", "ar": "الشبكات"}}).status_code == 200


class TestLead:
    """Omar leads Networks and is in Payroll, which Huda leads."""

    def lead(self, user, team, person, is_lead):
        body = {"person": str(person.id), "is_lead": is_lead}
        return caller(user)("PATCH", f"teams/{team.id}/members/", body).status_code

    def test_makes_others_lead_and_steps_down(self, org):
        assert self.lead(org.Omar, org.networks, org.Lina, True) == 204
        assert leads(org.networks) == {"Omar", "Lina"}
        assert self.lead(org.Omar, org.networks, org.Omar, False) == 204
        assert leads(org.networks) == {"Lina"}
        assert self.lead(org.Omar, org.networks, org.Omar, True) == 403, "a member again"
        rows = caller(org.Omar)("GET", f"teams/{org.networks.id}/members/").json()["results"]
        assert [(row["display_name"], row["is_lead"]) for row in rows] == [("Lina", True), ("Omar", False)]
        entries = AuditEntry.objects.filter(action__startswith="team.lead", actor_id=org.Omar.id).order_by("id")
        assert [(entry.action, entry.before, entry.after) for entry in entries] == [
            ("team.lead_added", None, {"user_id": str(org.Lina.id)}),
            ("team.lead_removed", {"user_id": str(org.Omar.id)}, None),
        ]

    def test_is_always_a_member(self, org):
        assert self.lead(org.Omar, org.networks, org.Dana, True) == 404
        assert (
            caller(org.Omar)("DELETE", f"teams/{org.networks.id}/members/", {"person": str(org.Omar.id)}).status_code
            == 204
        )
        assert leads(org.networks) == set()
        with changes.change(org.Adam) as ch:
            teams.add_member(ch, org.networks, org.Omar)
        assert leads(org.networks) == set(), "who comes back does not lead again by itself"

    def test_last_one_may_go_and_the_managers_act(self, org):
        assert self.lead(org.Omar, org.networks, org.Omar, False) == 204
        for manager in (org.Mona, org.Adam):
            assert self.lead(manager, org.networks, org.Lina, True) == 204
            assert leads(org.networks) == {"Lina"}
            assert self.lead(manager, org.networks, org.Lina, False) == 204

    def test_of_one_team_has_nothing_in_another(self, org):
        assert self.lead(org.Omar, org.payroll, org.Omar, True) == 403
        assert self.lead(org.Huda, org.networks, org.Lina, True) == 404
        assert leads(org.payroll) == {"Huda"}

    def test_who_is_deactivated_leads_nobody(self, org):
        org.Omar.is_active = False
        org.Omar.save()
        assert caller(org.Omar)("GET", f"teams/{org.networks.id}/members/").status_code in (401, 403)


@pytest.mark.feature("access")
class TestNobodyGivesMoreThanTheyHold:
    def add(self, user, team, person, **more):
        return caller(user)("POST", f"teams/{team.id}/members/", {"person": str(person.id), **more})

    def test_a_lead_gives_what_the_team_holds(self, org, web):
        give([{"kind": "team", "id": org.networks.id}], "editor", web)
        assert self.add(org.Omar, org.networks, org.Dana).status_code == 204
        assert access.tier(org.Dana.id, web["project"]) == 15

    def test_a_manager_who_is_not_in_the_team_does_not(self, org, web):
        give([{"kind": "team", "id": org.networks.id}], "editor", web)
        response = self.add(org.Mona, org.networks, org.Dana)
        assert refusal(response) == (403, "confers_more_than_you_hold")
        assert response.json()["details"] == {"team": str(org.networks.id)}
        assert str(web["project"]) not in response.content.decode()
        assert access.tier(org.Dana.id, web["project"]) == 0
        assert self.add(org.Mona, org.networks, org.Mona, reason="x").status_code == 403, "nor to herself"

    def test_who_stopped_being_in_the_team_gives_nothing(self, org, web):
        """Omar manages IT too, so he may still choose the members, but he does not hold what it holds any more."""
        give([{"kind": "team", "id": org.networks.id}], "editor", web)
        give(org.Omar, "manager", {"department": org.it.id})
        with changes.change(org.Adam) as ch:
            teams.remove_member(ch, org.networks, org.Omar)
        assert refusal(self.add(org.Omar, org.networks, org.Dana)) == (403, "confers_more_than_you_hold")
        assert refusal(self.add(org.Omar, org.networks, org.Omar, reason="x")) == (403, "confers_more_than_you_hold")

    @pytest.mark.feature("access")
    def test_who_joins_by_themselves_says_why(self, org):
        assert refusal(self.add(org.Mona, org.networks, org.Mona)) == (422, "reason_required")
        assert self.add(org.Mona, org.networks, org.Mona, reason="On call this month").status_code == 204
        before = AuditEntry.objects.filter(action="access.self_granted").count()
        lead = {"person": str(org.Mona.id), "is_lead": True}
        assert caller(org.Mona)("PATCH", f"teams/{org.networks.id}/members/", lead).status_code == 204
        assert AuditEntry.objects.filter(action="access.self_granted").count() == before, "leading opens nothing"

    def test_choosing_members_is_not_giving_roles(self, org, web):
        body = {
            "role": str(roles.builtin("reader").id),
            "audience": [{"kind": "team", "id": str(org.networks.id)}],
            "place": {"project": str(web["project"])},
        }
        for user in (org.Mona, org.Omar):
            assert refusal(caller(user)("POST", "grants/", body)) == (403, "forbidden")


@pytest.mark.feature("departments")
def test_members_come_from_any_department_and_are_in_many_teams(org):
    with changes.change(org.Adam) as ch:
        departments.add_member(ch, org.hr, org.Dana)
    for user, team in ((org.Omar, org.networks), (org.Huda, org.payroll)):
        body = {"person": str(org.Dana.id)}
        assert caller(user)("POST", f"teams/{team.id}/members/", body).status_code == 204
    assert labels(caller(org.Dana)("GET", "teams/")) == ["Networks", "Payroll"]
    assert TeamMember.objects.filter(user=org.Dana).count() == 2


@pytest.mark.feature("departments")
def test_who_is_taken_out_loses_the_access_at_once(org, web):
    give([{"kind": "team", "id": org.networks.id}], "editor", web)
    assert access.tier(org.Lina.id, web["project"]) == 15
    body = {"person": str(org.Lina.id)}
    assert caller(org.Omar)("DELETE", f"teams/{org.networks.id}/members/", body).status_code == 204
    assert access.tier(org.Lina.id, web["project"]) == 0


def test_a_team_in_use_stays_and_says_where(org, web):
    """The manager of its department reads the names of the places she may know, and of the others how many."""
    entries = [{"kind": "team", "id": org.networks.id}]
    give(entries, "resolver", {"department": org.it.id})
    give(entries, "editor", web)
    uses = {"uses": [{"kind": "grant", "place": {"department": str(org.it.id)}, "label": "IT", "role": "Resolver"}]}
    call, address = caller(org.Mona), f"teams/{org.networks.id}/"
    response = call("DELETE", address)
    assert refusal(response) == (409, "team_in_use")
    assert response.json()["details"] == uses | {"hidden": {"project": 1}}
    assert call("GET", f"{address}usage/").json() == response.json()["details"]
    assert Team.objects.filter(id=org.networks.id).exists()


def test_team_page_lists_visible_roles_without_deletion_details(org, web):
    entries = [{"kind": "team", "id": org.networks.id}]
    give(entries, "resolver", {"department": org.it.id})
    give(entries, "editor", web)
    path = f"teams/{org.networks.id}/usage/"
    for person in (org.Omar, org.Lina):
        assert caller(person)("GET", path).status_code == 403
        result = caller(person)("GET", path + "?roles=1")
        assert result.json() == {
            "uses": [
                {"kind": "grant", "place": {"project": str(web["project"])}, "label": "Website", "role": "Editor"}
            ],
            "hidden": {},
        }
    assert caller(org.Dana)("GET", path + "?roles=1").status_code == 404


def test_the_old_addresses_are_gone(org):
    for path in ("groups/", f"groups/{org.networks.id}/", f"groups/{org.networks.id}/members/"):
        assert caller(org.Adam)("GET", path).status_code == 404


def test_the_department_of_a_team_stays(org):
    with pytest.raises(ProtectedError), changes.automatic():
        Department.objects.get(id=org.it.id).delete()
