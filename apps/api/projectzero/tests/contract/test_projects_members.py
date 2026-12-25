# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.org import access, changes, projector, roles
from projectzero.org.models import Department, DepartmentMember, Grant, Role, Team, TeamMember
from projectzero.tests.give import EVERYONE, ORG, give, take
from plane.celery import app
from plane.db.models import (
    Project,
    ProjectIdentifier,
    ProjectMember,
    ProjectUserProperty,
    State,
    Workspace,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

W = "/api/workspaces/northwind/"
MARKER = "CANARY-closed"


@pytest.fixture(autouse=True)
def sent(monkeypatch):
    """(name, arguments) of the tasks given to the broker."""
    tasks = []
    monkeypatch.setattr(app, "send_task", lambda name, args=None, *rest, **kw: tasks.append((name, args)))
    return tasks


@pytest.fixture
def person(make_user, workspace):
    """`person("sara")`: a signed-in client of somebody who works here and has no role."""

    def make(name):
        client = Client()
        client.user = make_user(f"{name}@example.com", display_name=name)
        projector.project([client.user.id])
        client.force_login(client.user)
        return client

    return make


@pytest.fixture
def sara(person):
    return person("sara")


@pytest.fixture
def omar(person):
    return person("omar")


@pytest.fixture
def web(workspace):
    project = Project.objects.create(
        name="Website",
        identifier="WEB",
        description=MARKER,
        workspace=workspace,
        network=0,
        guest_view_all_features=True,
    )
    ProjectIdentifier.objects.create(name="WEB", project=project, workspace=workspace)
    return project


@pytest.fixture
def manager(person, web):
    """Huda manages the project."""
    client = person("huda")
    give(client.user, "manager", {"project": web.id})
    return client


@pytest.fixture
def members(web):
    return f"{W}projects/{web.id}/members/"


@pytest.fixture
def design(omar):
    """A team with Omar in it."""
    with changes.automatic():
        team = Team.objects.create(name_en="Design", name_ar="التصميم")
        TeamMember.objects.create(team=team, user=omar.user)
    return team


def send(client, method, url, body=None):
    return client.generic(method, url, json.dumps(body or {}), "application/json")


def refusal(response):
    return response.status_code, response.json()["code"]


def row(project, user):
    """(level, active) of the one membership row."""
    [found] = ProjectMember.all_objects.filter(project=project, member=user).values_list("role", "is_active")
    return found


def row_url(members, project, user):
    return f"{members}{ProjectMember.objects.get(project=project, member=user).id}/"


def held(project, user):
    """The keys of the roles that the person was given by name."""
    found = Grant.objects.filter(project=project, revoked_at=None, audience__entries__user=user)
    return sorted(found.values_list("role__key", flat=True))


def rows(client, members):
    return {row["member"]: row for row in client.get(members).json()}


@pytest.mark.feature("access")
class TestCreatingAProject:
    BODY = {"name": "App", "identifier": "app", "network": 2, "guest_view_all_features": False, "project_lead": None}

    @pytest.fixture
    def creator(self, sara):
        give(sara.user, ["org.project.create"], ORG)
        return sara

    @pytest.mark.feature("access")
    def test_its_creator_manages_it_for_good(self, creator):
        Workspace.objects.update(timezone="Asia/Riyadh")
        answer = send(creator, "POST", f"{W}projects/", self.BODY)
        assert answer.status_code == 201
        project = Project.objects.get(identifier="APP")
        assert (project.network, project.guest_view_all_features, project.intake_view) == (0, True, False)
        assert project.timezone == "Asia/Riyadh"
        assert State.all_state_objects.filter(project=project).count() == 7  # Six workflow groups plus triage.
        assert State.objects.filter(project=project, group="started", pz_status__status__group="blocked").exists()
        assert ProjectUserProperty.objects.filter(project=project, user=creator.user).count() == 1

        shown = answer.json()
        assert (shown["id"], shown["member_role"], shown["members"]) == (
            str(project.id),
            20,
            [str(creator.user.id)],
        )
        assert held(project, creator.user) == ["manager"]
        before = list(ProjectMember.all_objects.values())
        projector.reconcile()
        assert list(ProjectMember.all_objects.values()) == before
        assert row(project, creator.user) == (20, True)
        assert send(creator, "PATCH", f"{W}projects/{project.id}/", {"name": "Our app"}).status_code == 200

        entry = AuditEntry.objects.get(action="project.created")
        assert (entry.target_id, entry.target_ref, entry.actor_id) == (str(project.id), "APP", creator.user.id)

    def test_whoever_leads_it_manages_it_too(self, creator, omar):
        body = self.BODY | {"project_lead": str(omar.user.id)}
        assert send(creator, "POST", f"{W}projects/", body).status_code == 201
        project = Project.objects.get(identifier="APP")
        assert row(project, omar.user) == row(project, creator.user) == (20, True)

    def test_refusals_look_as_planes_window_expects_them(self, creator, web):
        answer = send(creator, "POST", f"{W}projects/", {"name": "Website", "identifier": "WEB"})
        assert answer.status_code == 400
        assert answer.json() == {
            "name": ["PROJECT_NAME_ALREADY_EXIST"],
            "identifier": ["PROJECT_IDENTIFIER_ALREADY_EXIST"],
        }
        assert creator.generic("POST", f"{W}projects/", "[1]", "application/json").status_code == 400
        assert Project.objects.count() == 1

    def test_it_needs_the_permission_and_the_list_does_not(self, sara, web):
        give(sara.user, "editor", {"project": web.id})
        assert refusal(send(sara, "POST", f"{W}projects/", self.BODY)) == (403, "forbidden")
        assert not Project.objects.filter(identifier="APP").exists()
        assert [project["id"] for project in sara.get(f"{W}projects/").json()] == [str(web.id)]


@pytest.mark.feature("access")
class TestWhatAnyoneMayAsk:
    def test_a_taken_code_is_taken_and_nothing_more(self, sara, manager):
        url = f"{W}project-identifiers/?name="
        for client in (sara, manager):
            assert client.get(f"{url}web").json() == {"exists": 1}
            assert client.get(f"{url}NEW").json() == {"exists": 0}
        assert sara.get(url).status_code == 400
        assert send(sara, "DELETE", url, {"name": "NEW"}).status_code == 404

    def test_the_last_visited_projects_are_those_they_are_still_in(self, sara, web, workspace):
        url = "/api/users/last-visited-workspace/"
        grant = give(sara.user, "editor", {"project": web.id})
        answer = sara.get(url).json()
        assert answer["workspace_details"]["slug"] == "northwind"
        [membership] = answer["project_details"]
        assert (membership["role"], membership["project"]["description"]) == (15, MARKER)

        take(grant)
        assert sara.get(url).json()["project_details"] == []
        # What Plane leaves behind when it marks a membership or a project as deleted.
        row = ProjectMember.objects.filter(member=sara.user)
        row.update(is_active=True, deleted_at=timezone.now())
        assert MARKER not in sara.get(url).content.decode()
        ProjectMember.all_objects.update(deleted_at=None)
        Project.objects.update(deleted_at=timezone.now())
        assert MARKER not in sara.get(url).content.decode()


@pytest.mark.feature("access")
class TestMembers:
    def test_one_from_first_to_last(self, manager, sara, web, members, sent):
        body = {"members": [{"member_id": str(sara.user.id), "role": 15}]}
        added = send(manager, "POST", members, body)
        assert added.status_code == 201
        [shown] = added.json()
        member = roles.builtin("editor")
        assert shown == {
            "id": shown["id"],
            "member": str(sara.user.id),
            "project": str(web.id),
            "role": 15,
            "original_role": 15,
            "created_at": shown["created_at"],
            "pz": {
                "name": "sara",
                "roles": [
                    {"id": str(member.id), "key": "editor", "name": {"en": "Editor", "ar": "محرّر", "label": "Editor"}}
                ],
                "via": [{"kind": "person", "id": str(sara.user.id), "label": "sara", "role": str(member.id)}],
            },
        }
        assert (held(web, sara.user), row(web, sara.user)) == (["editor"], (15, True))
        [(task, arguments)] = sent
        assert task.endswith("project_add_user_email") and str(arguments[1]) == shown["id"]

        changed = send(manager, "PATCH", f"{members}{shown['id']}/", {"role": 5})
        assert changed.status_code == 200
        assert (changed.json()["role"], changed.json()["member"]["id"]) == (5, str(sara.user.id))
        assert [role["key"] for role in changed.json()["pz"]["roles"]] == ["reader"]
        assert "preferences" not in changed.json()
        assert (held(web, sara.user), row(web, sara.user)) == (["reader"], (5, True))

        assert send(manager, "DELETE", f"{members}{shown['id']}/").status_code == 204
        assert (held(web, sara.user), row(web, sara.user)) == ([], (5, False))
        projector.reconcile()
        assert row(web, sara.user) == (5, False)
        assert str(sara.user.id) not in rows(manager, members)

    def test_our_roles_are_taken_by_their_id(self, manager, sara, web, members):
        with changes.automatic():
            accountant = Role.objects.create(
                name_en="Accountant", tier=5, permissions=["project.read", "project.money.read"]
            )
        body = {"members": [{"member_id": str(sara.user.id), "role": str(accountant.id)}]}
        [shown] = send(manager, "POST", members, body).json()
        assert (shown["role"], shown["pz"]["roles"][0]["name"]["label"]) == (5, "Accountant")
        assert access.can(sara.user.id, "project.money.read", {"project": web.id})
        url = f"{members}{shown['id']}/"
        assert send(manager, "PATCH", url, {"role": str(roles.builtin("editor").id)}).status_code == 200
        assert not access.can(sara.user.id, "project.money.read", {"project": web.id})
        assert refusal(send(manager, "PATCH", url, {"role": str(roles.builtin("resolver").id)})) == (422, "wrong_place")

    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"members": []},
            {"members": [{"role": 15}]},
            {"members": [{"member_id": "SARA", "role": 10}]},
            {"members": [{"member_id": "SARA", "role": True}]},
            {"members": [{"member_id": "SARA"}, {"member_id": str(uuid.uuid4()), "role": 5}]},
            {"audience": {"kind": "team", "id": str(uuid.uuid4())}, "role": 5},
            {"audience": {"kind": "team"}},
        ],
    )
    def test_a_body_that_does_not_fit_changes_nothing(self, manager, sara, members, body):
        before = Grant.objects.count()
        body = json.loads(json.dumps(body).replace("SARA", str(sara.user.id)))
        assert refusal(send(manager, "POST", members, body)) == (422, "invalid")
        assert Grant.objects.count() == before

    def test_the_keys_that_plane_would_store_are_not_read(self, manager, sara, web, members):
        give(sara.user, "editor", {"project": web.id})
        url = row_url(members, web, sara.user)
        assert refusal(send(manager, "PATCH", url, {"is_active": False})) == (422, "invalid")
        assert send(manager, "PATCH", url, {"role": 15, "is_active": False}).status_code == 200
        assert row(web, sara.user) == (15, True)

    def test_those_named_in_the_same_grant_keep_their_role(self, manager, sara, omar, web, members):
        both = [{"kind": "person", "id": client.user.id} for client in (sara, omar)]
        give(both, "editor", {"project": web.id})
        assert send(manager, "DELETE", row_url(members, web, sara.user)).status_code == 204
        assert (held(web, sara.user), held(web, omar.user)) == ([], ["editor"])
        assert (row(web, sara.user), row(web, omar.user)) == ((15, False), (15, True))

    def test_a_manager_may_step_down(self, manager, web, members):
        assert send(manager, "PATCH", row_url(members, web, manager.user), {"role": 5}).status_code == 200
        assert (held(web, manager.user), row(web, manager.user)) == (["reader"], (5, True))
        assert send(manager, "PATCH", row_url(members, web, manager.user), {"role": 20}).status_code == 403


@pytest.mark.feature("access")
class TestWhoMayChangeThem:
    @pytest.mark.parametrize("role", ["editor", "reader", "maintainer"])
    def test_only_those_with_the_permission(self, sara, manager, web, members, role):
        give(sara.user, role, {"project": web.id})
        url = row_url(members, web, manager.user)
        for method, address in (("POST", members), ("PATCH", url), ("DELETE", url)):
            assert refusal(send(sara, method, address, {"role": 5})) == (403, "forbidden")
        assert sara.get(members).status_code == sara.get(url).status_code == 200

    @pytest.mark.feature("access")
    def test_nobody_gives_more_than_they_hold(self, sara, omar, web, members):
        give(sara.user, ["project.read", "project.access.grant", "project.items.write"], {"project": web.id})
        give(omar.user, "reader", {"project": web.id})
        too_much = "cannot_grant_more_than_you_hold"
        new = {"members": [{"member_id": str(omar.user.id), "role": 20}]}
        assert refusal(send(sara, "POST", members, new)) == (403, too_much)
        assert refusal(send(sara, "PATCH", row_url(members, web, omar.user), {"role": 20})) == (403, too_much)
        everyone = {"audience": EVERYONE, "role": 20}
        assert refusal(send(sara, "POST", members, everyone)) == (403, too_much)
        assert (held(web, omar.user), row(web, omar.user)) == (["reader"], (5, True))

    @pytest.mark.feature("access")
    def test_giving_oneself_more_needs_a_reason(self, sara, web, members):
        give(sara.user, "reader", {"project": web.id})
        give(sara.user, ["org.access.manage"], ORG)
        url = row_url(members, web, sara.user)
        assert refusal(send(sara, "PATCH", url, {"role": 20})) == (422, "reason_required")
        assert send(sara, "PATCH", url, {"role": 20, "reason": "Huda is on leave"}).status_code == 200
        assert row(web, sara.user) == (20, True)

    @pytest.mark.feature("access")
    def test_a_project_they_are_not_in_looks_like_one_that_does_not_exist(self, sara, manager, web, members):
        give(sara.user, "admin", ORG)
        url = row_url(members, web, manager.user)
        for method, address in (("GET", members), ("POST", members), ("GET", url), ("PATCH", url), ("DELETE", url)):
            closed = send(sara, method, address, {"role": 5})
            missing = send(sara, method, address.replace(str(web.id), str(uuid.uuid4())), {"role": 5})
            assert closed.status_code == 404
            assert closed.content == missing.content

    def test_a_row_of_another_project_is_not_found(self, manager, sara, members, workspace):
        other = Project.objects.create(name="App", identifier="APP", workspace=workspace, network=0)
        give(sara.user, "editor", {"project": other.id})
        url = row_url(members, other, sara.user)
        assert refusal(send(manager, "PATCH", url, {"role": 5})) == (404, "not_found")
        assert refusal(send(manager, "DELETE", url)) == (404, "not_found")
        assert row(other, sara.user) == (15, True)


@pytest.mark.feature("departments")
class TestTeamsAndDepartments:
    def test_a_team_from_first_to_last(self, manager, omar, web, members, design):
        added = send(manager, "POST", members, {"audience": {"kind": "team", "id": str(design.id)}, "role": 15})
        assert added.status_code == 201
        member = roles.builtin("editor")
        team = {"kind": "team", "id": str(design.id), "label": "Design"}
        assert added.json() == {
            "id": str(Grant.objects.get(audience__entries__team=design).id),
            "role": {"id": str(member.id), "key": "editor", "name": {"en": "Editor", "ar": "محرّر", "label": "Editor"}},
            "audience": [team],
            "place": {"project": str(web.id)},
            "by": {"id": str(manager.user.id), "display_name": "huda"},
            "since": added.json()["since"],
        }
        assert row(web, omar.user) == (15, True)
        answer = manager.get(f"{members}?audiences=true").json()
        assert answer["audiences"] == [added.json()]
        assert answer["results"] == manager.get(members).json()
        assert rows(manager, members)[str(omar.user.id)]["pz"]["via"] == [team | {"role": str(member.id)}]

        assert send(manager, "DELETE", f"/api/pz/grants/{added.json()['id']}/").status_code == 204
        assert row(web, omar.user) == (15, False)
        assert manager.get(f"{members}?audiences=true").json()["audiences"] == []

    def test_a_person_in_one_is_removed_there_and_not_here(self, manager, omar, web, members, design):
        give([{"kind": "team", "id": design.id}], "editor", {"project": web.id})
        url = row_url(members, web, omar.user)
        assert refusal(send(manager, "DELETE", url)) == (409, "access_through_team")
        assert row(web, omar.user) == (15, True)

        # What they have by name besides is taken, and the rest stays.
        assert send(manager, "PATCH", url, {"role": 20}).json()["role"] == 20
        both = rows(manager, members)[str(omar.user.id)]["pz"]
        assert [role["key"] for role in both["roles"]] == ["editor", "manager"]
        assert [way["kind"] for way in both["via"]] == ["team", "person"]
        assert send(manager, "DELETE", url).status_code == 204
        assert row(web, omar.user) == (15, True)

    def test_a_department_and_everyone(self, manager, sara, omar, web, members):
        with changes.automatic():
            it = Department.objects.create(code="IT", name_en="IT")
            DepartmentMember.objects.create(department=it, user=sara.user)
        for audience, role in (({"kind": "department", "id": str(it.id)}, 15), (EVERYONE, 5)):
            assert send(manager, "POST", members, {"audience": audience, "role": role}).status_code == 201
        assert (row(web, sara.user), row(web, omar.user)) == ((15, True), (5, True))
        shown = rows(manager, members)
        assert [way["kind"] for way in shown[str(sara.user.id)]["pz"]["via"]] == ["department", "everyone"]
        assert [way["kind"] for way in shown[str(omar.user.id)]["pz"]["via"]] == ["everyone"]

    def test_teams_are_named_only_to_those_who_decide(self, sara, omar, manager, web, members, design):
        give(sara.user, "editor", {"project": web.id})
        give([{"kind": "team", "id": design.id}], "reader", {"project": web.id})
        answer = sara.get(f"{members}?audiences=true")
        assert "Design" not in answer.content.decode() and str(design.id) not in answer.content.decode()
        assert answer.json()["audiences"] == []
        for shown in answer.json()["results"]:
            assert shown["pz"]["roles"] and shown["pz"]["via"] == []

    def test_the_list_takes_the_same_queries_for_any_number(
        self, manager, person, web, members, design, django_assert_max_num_queries
    ):
        give([{"kind": "team", "id": design.id}], "reader", {"project": web.id})
        with CaptureQueriesContext(connection) as few:
            manager.get(members)
        for name in "abcde":
            give(person(name).user, "editor", {"project": web.id})
        with django_assert_max_num_queries(len(few)):
            assert len(manager.get(members).json()) == 7
