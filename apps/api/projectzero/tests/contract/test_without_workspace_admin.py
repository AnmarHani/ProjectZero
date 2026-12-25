# SPDX-License-Identifier: AGPL-3.0-only

"""Plane's screens, with their own addresses, for people who work in a project while nobody is a workspace admin."""

import json
import re
import uuid

import pytest
from django.test import Client, RequestFactory

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import not_found_response
from projectzero.core.models import OrgSettings
from projectzero.org.gate.decisions import DECISIONS
from projectzero.tests.give import ORG, give
from plane.celery import app
from plane.db.models import FileAsset, Issue, IssueView, Project, State, UserFavorite, Workspace, WorkspaceMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

W = "/api/workspaces/northwind/"
FILES = "/api/assets/v2/workspaces/northwind/"
PNG = {"name": "a.png", "type": "image/png", "size": 1000}


@pytest.fixture(autouse=True)
def no_tasks(monkeypatch):
    monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)


@pytest.fixture
def project(workspace):
    project = Project.objects.create(
        name="Website", identifier="WEB", workspace=workspace, network=0, guest_view_all_features=True
    )
    for name, group in {"Todo": "unstarted", "Done": "completed"}.items():
        State.objects.create(name=name, project=project, group=group, default=name == "Todo", color="#000")
    return project


@pytest.fixture
def item(project):
    return Issue.objects.create(name="Fix the login page", project=project, workspace=project.workspace)


class Person:
    """Signed in to Plane. Calls return the parsed answer and fail unless it has the expected status."""

    def __init__(self, user):
        self.user = user
        self.client = Client()
        self.client.force_login(user)

    def send(self, method, url, body=None):
        return self.client.generic(method, url, json.dumps(body) if body else "", content_type="application/json")

    def __call__(self, method, url, body=None, status=200):
        response = self.send(method, url, body)
        assert response.status_code == status, f"{method} {url}: {response.content[:500]}"
        return json.loads(response.content) if response.content else None


@pytest.fixture
def person(make_user, workspace):
    """`person("editor", {"project": id})`, or `person()` for somebody who only works here."""

    def make(role="reader", place=None):
        user = make_user(f"{uuid.uuid4().hex}@example.com")
        give(user, role, place) if place else give(user, [], ORG)
        assert set(WorkspaceMember.objects.values_list("role", flat=True)) == {15}
        return Person(user)

    return make


@pytest.fixture
def manager(person, project):
    return person("manager", {"project": project.id})


@pytest.fixture
def member(person, project):
    return person("editor", {"project": project.id})


@pytest.fixture
def org_admin(person):
    return person("admin", ORG)


@pytest.fixture
def p(project):
    return f"{W}projects/{project.id}/"


@pytest.mark.parametrize("who", ["member", "manager"])
class TestDailyWork:
    @pytest.fixture
    def ask(self, request, who):
        return request.getfixturevalue(who)

    def test_work_items(self, ask, p, project):
        item = ask("POST", f"{p}issues/", {"name": "New", "description_html": "<p>x</p>"}, 201)
        url = f"{p}issues/{item['id']}/"
        done = project.project_state.get(name="Done")
        ask("PATCH", url, {"name": "Renamed", "priority": "high"}, 204)
        ask("PATCH", url, {"state_id": str(done.id), "sort_order": 10}, 204)
        dates = {"id": item["id"], "start_date": "2026-01-01", "target_date": "2026-01-05"}
        ask("POST", f"{p}issue-dates/", {"updates": [dates]})
        answer = ask("GET", url)
        assert (answer["name"], answer["state_id"], answer["target_date"]) == ("Renamed", str(done.id), "2026-01-05")
        ask("DELETE", url, status=204)
        assert not Issue.objects.filter(id=item["id"]).exists()

    def test_comments(self, ask, p, item):
        url = f"{p}issues/{item.id}/comments/"
        comment = ask("POST", url, {"comment_html": "<p>Hello</p>"}, 201)
        ask("PATCH", f"{url}{comment['id']}/", {"comment_html": "<p>Hello again</p>"})
        ask("POST", f"{p}comments/{comment['id']}/reactions/", {"reaction": "128077"}, 201)
        ask("DELETE", f"{url}{comment['id']}/", status=204)

    def test_attachments(self, ask, project, item):
        url = f"{FILES}projects/{project.id}/issues/{item.id}/attachments/"
        file = ask("POST", url, PNG)
        ask("PATCH", f"{url}{file['asset_id']}/", {}, 204)
        assert [row["id"] for row in ask("GET", url)] == [file["asset_id"]]
        ask("DELETE", f"{url}{file['asset_id']}/", status=204)

    @pytest.mark.parametrize("kind", ["cycle", "module"])
    def test_cycles_and_modules(self, ask, p, item, kind):
        items = "cycle-issues" if kind == "cycle" else "issues"
        made = ask("POST", f"{p}{kind}s/", {"name": "One"}, 201)
        url = f"{p}{kind}s/{made['id']}/"
        assert ask("PATCH", url, {"name": "Two"})["name"] == "Two"
        ask("POST", f"{url}{items}/", {"issues": [str(item.id)]}, 201)
        assert ask("GET", f"{url}{items}/")["total_count"] == 1
        ask("DELETE", url, status=204)

    def test_pages(self, ask, p):
        page = ask("POST", f"{p}pages/", {"name": "Plan", "description_html": "<p></p>"}, 201)
        url = f"{p}pages/{page['id']}/"
        assert ask("PATCH", url, {"name": "Plan B"})["name"] == "Plan B"
        ask("PATCH", f"{url}description/", {"description_html": "<p>First</p>"})
        ask("POST", f"{url}archive/")
        ask("DELETE", url, status=204)

    @pytest.mark.parametrize("place", ["project", "workspace"])
    def test_saved_views(self, ask, p, place):
        url = f"{p if place == 'project' else W}views/"
        view = ask("POST", url, {"name": "Urgent", "filters": {"priority": ["urgent"]}}, 201)
        assert ask("PATCH", f"{url}{view['id']}/", {"name": "On fire"})["name"] == "On fire"
        assert "On fire" in [row["name"] for row in ask("GET", url)]
        ask("DELETE", f"{url}{view['id']}/", status=204)

    def test_drafts(self, ask, p, project):
        url = f"{W}draft-issues/"
        drafts = [ask("POST", url, {"name": name, "project_id": str(project.id)}, 201) for name in ("One", "Two")]
        ask("PATCH", f"{url}{drafts[0]['id']}/", {"name": "Three"}, 204)
        assert {row["name"] for row in ask("GET", url)["results"]} == {"Two", "Three"}
        ask("POST", f"{W}draft-to-issue/{drafts[0]['id']}/", {"name": "Three", "project_id": str(project.id)}, 201)
        ask("DELETE", f"{url}{drafts[1]['id']}/", status=204)

    def test_home_and_own_settings(self, ask):
        widgets = ask("GET", f"{W}home-preferences/")
        ask("PATCH", f"{W}home-preferences/{widgets[0]['key']}/", {"is_enabled": False})
        link = ask("POST", f"{W}quick-links/", {"url": "https://example.com", "title": "Wiki"}, 201)
        ask("DELETE", f"{W}quick-links/{link['id']}/", status=204)
        note = ask("POST", f"{W}stickies/", {"name": "Note"}, 201)
        ask("DELETE", f"{W}stickies/{note['id']}/", status=204)
        ask("PATCH", "/api/users/me/", {"first_name": "Sara"})
        ask("PATCH", "/api/users/me/profile/", {"language": "ar"})

    @pytest.mark.parametrize(
        "path",
        [
            "projects/",
            "projects/details/",
            "members/",
            "labels/",
            "states/",
            "estimates/",
            "cycles/",
            "modules/",
            "views/",
            "issues/?per_page=50&cursor=50:0:0",
            "search/?search=login&workspace_search=true",
            "entity-search/?query=login&query_type=issue,project,page&count=5",
            "users/notifications/?per_page=30&cursor=30:0:0",
            "users/notifications/unread/",
            "workspace-members/me/",
            "sidebar-preferences/",
            "recent-visits/",
            "user-favorites/",
            "user-stats/{me}/",
            "user-profile/{me}/",
            "user-activity/{me}/?per_page=10",
            "user-issues/{me}/?assignees={me}&per_page=50&cursor=50:0:0",
            "project-stats/?project_ids={project}",
            "advance-analytics/?tab=overview&project_ids={project}",
            "advance-analytics-stats/?type=work-items&project_ids={project}",
            "advance-analytics-charts/?type=projects&project_ids={project}",
            "export-issues/?per_page=10&cursor=10:0:0",
            "projects/{project}/",
            "projects/{project}/members/",
            "projects/{project}/states/",
            "projects/{project}/search-issues/?search=login&workspace_search=true",
            "projects/{project}/advance-analytics/?tab=work-items",
            "projects/{project}/advance-analytics-stats/?type=work-items",
            "projects/{project}/advance-analytics-charts/?type=custom-work-items&x_axis=PRIORITY",
            # One for each layout: list, board, calendar, table, timeline
            "projects/{project}/issues/?group_by=state_id&order_by=sort_order&per_page=50&cursor=50:0:0",
            "projects/{project}/issues/?group_by=state_id&sub_group_by=priority&per_page=30&cursor=30:0:0",
            "projects/{project}/issues/?group_by=target_date&target_date=2026-01-01;after,2026-01-31;before"
            "&per_page=4&cursor=4:0:0",
            "projects/{project}/issues/?order_by=-created_at&sub_issue=true&per_page=100&cursor=100:0:0",
            "projects/{project}/issues/?order_by=sort_order&per_page=100&cursor=100:0:0",
            "/api/users/me/",
            "/api/users/me/settings/",
            "/api/users/me/profile/",
            "/api/users/me/workspaces/",
            "/api/users/me/workspaces/northwind/project-roles/",
            "/api/users/me/notification-preferences/",
        ],
    )
    def test_screens_open(self, ask, project, item, path):
        path = path.format(project=project.id, me=ask.user.id)
        ask("GET", path if path.startswith("/api/") else W + path)


class TestProjectSettings:
    def test_labels_and_states_are_for_managers(self, manager, member, p):
        for path, body, status in (
            ("issue-labels/", {"name": "Bug", "color": "#f00"}, 201),
            ("states/", {"name": "In review", "color": "#00f", "group": "started"}, 200),
        ):
            made = manager("POST", p + path, body, status)
            url = f"{p}{path}{made['id']}/"
            assert manager("PATCH", url, {"name": "Other"})["name"] == "Other"
            member("POST", p + path, body, 403)
            member("PATCH", url, {"name": "Mine"}, 403)
            manager("DELETE", url, status=204)

    def test_intake_is_off_until_the_manager_turns_it_on(self, manager, member, project, p):
        url = f"{W}projects/{project.id}/"
        assert manager("GET", url)["inbox_view"] is False
        assert manager("PATCH", url, {"inbox_view": True})["inbox_view"] is True
        waiting = member("POST", f"{p}inbox-issues/", {"issue": {"name": "Idea", "priority": "low"}})
        manager("PATCH", f"{p}inbox-issues/{waiting['issue']['id']}/", {"status": 1})
        assert manager("PATCH", url, {"inbox_view": False})["inbox_view"] is False

    def test_the_manager_changes_the_project(self, manager, member, project, p):
        url = f"{W}projects/{project.id}/"
        member("PATCH", url, {"name": "Mine"}, 403)
        changed = manager("PATCH", url, {"name": "New website", "cycle_view": True, "timezone": "Asia/Riyadh"})
        assert (changed["name"], changed["cycle_view"], changed["timezone"]) == ("New website", True, "Asia/Riyadh")
        manager("POST", f"{p}archive/")
        manager("DELETE", f"{p}archive/", status=204)
        manager("DELETE", url, status=204)


class TestWorkspaceSettings:
    """Who holds `org.settings.manage` changes them, in place of Plane's workspace admin."""

    def test_name_and_time_zone(self, person, workspace):
        ask = person(["org.settings.manage"], ORG)
        answer = ask("PATCH", W, {"name": "Southwind", "timezone": "Asia/Riyadh"})
        assert (answer["name"], answer["timezone"], answer["slug"]) == ("Southwind", "Asia/Riyadh", "northwind")
        assert OrgSettings.get().timezone == "Asia/Riyadh"
        ask("PATCH", W, {"name": "Southwind"})
        assert {entry.action: entry.after for entry in AuditEntry.objects.filter(actor_id=ask.user.id)} == {
            "workspace.settings_changed": {"settings": ["name"]},
            "org.settings_changed": {"timezone": "Asia/Riyadh"},
        }
        assert AuditEntry.objects.count() == 2, "Nothing changed the second time"

    def test_what_stays_as_it_is(self, org_admin, workspace, make_user):
        file = FileAsset.objects.create(asset="x", size=1, workspace=workspace, entity_type="ISSUE_ATTACHMENT")
        body = {"slug": "other", "owner": str(make_user("x@example.com").id), "logo": "https://example.com/a.png"}
        org_admin("PATCH", W, {**body, "logo_asset": str(file.id)})
        before = (workspace.slug, workspace.owner_id, workspace.logo, workspace.logo_asset_id)
        workspace.refresh_from_db()
        assert (workspace.slug, workspace.owner_id, workspace.logo, workspace.logo_asset_id) == before
        org_admin("PATCH", W, {"name": "www.example.com"}, 422)

    def test_everybody_reads_and_nobody_else_changes(self, manager, workspace):
        assert manager("GET", W)["name"] == "Northwind"
        assert manager("PATCH", W, {"name": "Mine"}, 403)["code"] == "forbidden"
        assert manager("GET", W)["name"] == "Northwind"

    def test_nobody_deletes_it(self, org_admin, workspace):
        org_admin("DELETE", W, status=404)
        org_admin("PUT", W, {"name": "x", "slug": "x"}, 404)
        assert Workspace.objects.filter(id=workspace.id).exists()

    def test_the_logo(self, org_admin, manager, workspace):
        body = {**PNG, "entity_type": "WORKSPACE_LOGO", "entity_identifier": str(workspace.id)}
        manager("POST", FILES, body, 403)
        logo = org_admin("POST", FILES, body)
        assert logo["upload_data"]["fields"]["key"].startswith(str(workspace.id))
        url = f"{FILES}{logo['asset_id']}/"
        manager("PATCH", url, {}, 403)
        org_admin("PATCH", url, {}, 204)
        assert manager("GET", W)["logo_url"] == logo["asset_url"] == f"/api/assets/v2/static/{logo['asset_id']}/"
        assert manager.client.get(logo["asset_url"]).status_code == 302
        manager("DELETE", url, status=403)
        org_admin("DELETE", url, status=204)
        assert manager("GET", W)["logo_url"] is None
        assert [entry.after for entry in AuditEntry.objects.all()] == [{"settings": ["logo"]}] * 2
        org_admin("POST", FILES, {**body, "type": "image/svg+xml"}, 400)

    def test_other_files_are_still_planes(self, member, person, project):
        cover = {**PNG, "entity_type": "PROJECT_COVER", "entity_identifier": str(project.id)}
        member("POST", FILES, cover, 403)
        person("admin", ORG)("POST", FILES, cover, 403)
        picture = member("POST", FILES, {**PNG, "entity_type": "USER_AVATAR", "entity_identifier": str(member.user.id)})
        url = f"{FILES}{picture['asset_id']}/"
        member("PATCH", url, {}, 204)
        assert member.client.get(url).status_code == 302
        member("DELETE", url, status=204)
        member("POST", url, {}, 404)


class TestViewsOfOthers:
    @pytest.fixture
    def view(self, member, workspace):
        made = member("POST", f"{W}views/", {"name": "Urgent", "access": 1, "filters": {"priority": ["urgent"]}}, 201)
        return IssueView.objects.get(id=made["id"])

    def test_with_the_permission(self, org_admin, member, view, workspace):
        url = f"{W}views/{view.id}/"
        UserFavorite.objects.create(
            workspace=workspace, user=member.user, entity_type="view", entity_identifier=view.id
        )
        answer = org_admin("PATCH", url, {"name": "Everything urgent", "filters": {"priority": ["high"]}})
        assert (answer["name"], answer["owned_by"]) == ("Everything urgent", str(member.user.id))
        assert member("GET", url)["filters"] == {"priority": ["high"]}
        org_admin("DELETE", url, status=403)
        member.user.is_active = False
        member.user.save(update_fields=["is_active"])
        org_admin("DELETE", url, status=204)
        assert not IssueView.objects.exists() and not UserFavorite.objects.exists()

    def test_everyone_can_edit_details_but_cannot_take_over(self, manager, view):
        url = f"{W}views/{view.id}/"
        assert manager("GET", url)["name"] == "Urgent"
        manager("PATCH", url, {"description": "Review today"})
        manager("PATCH", url, {"name": "Mine", "access": 0}, 403)
        manager("DELETE", url, status=403)
        view.refresh_from_db()
        assert view.name == "Urgent"

    @pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
    def test_a_private_one_looks_like_none(self, org_admin, view, method):
        IssueView.objects.update(access=0)
        closed, missing = (org_admin.send(method, f"{W}views/{id}/") for id in (view.id, uuid.uuid4()))
        assert (closed.status_code, closed.content) == (404, missing.content)
        assert IssueView.objects.filter(id=view.id).exists()


def test_an_org_admin_is_a_stranger_in_every_project(org_admin, project, item):
    """Plane's workspace admin reads, changes and deletes every project, and lets themselves in."""

    def address(route, project):
        known = {"slug": "northwind", "project_id": project.id, "project_identifier": project.identifier}
        known |= {"pk": project.id} if route.endswith("/projects/<uuid:pk>/") else {"issue_id": item.id}
        return "/" + re.sub(r"<(?:\w+:)?(\w+)>", lambda name: str(known.get(name[1], item.id)), route)

    nowhere = Project(id=uuid.uuid4(), identifier="NONE")
    body = not_found_response(RequestFactory().get("/")).content
    calls = [
        (method, address(route, there))
        for route, by_method in DECISIONS.items()
        for method, decision in by_method.items()
        if decision.kind == "project"
        for there in (project, nowhere)
    ]
    assert len(calls) > 200
    answers = {call: org_admin.send(*call, {"name": "Mine"}) for call in calls}
    assert {call for call, answer in answers.items() if (answer.status_code, answer.content) != (404, body)} == set()

    for path in ("projects/", "projects/details/", "project-stats/"):
        assert org_admin("GET", W + path) == []
    for path in (f"projects/{project.id}/join/{uuid.uuid4()}/", "webhooks/"):
        org_admin("POST", W + path, {"url": "https://example.com"}, 404)
    project.refresh_from_db()
    assert project.name == "Website"
