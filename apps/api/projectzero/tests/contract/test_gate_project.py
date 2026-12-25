# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import hooks
from projectzero.org import access, changes, departments
from projectzero.org.models import ProjectPlace
from projectzero.tests.give import give
from plane.db.models import Issue, Module, Project, ProjectMember, State, WorkspaceMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

W = "/api/workspaces/northwind/"


@pytest.fixture(autouse=True)
def answers(monkeypatch):
    """Who answers the gate's questions. Empty, as if no other part of ProjectZero were loaded."""
    monkeypatch.setattr(hooks, "_hooks", {})
    return hooks._hooks


@pytest.fixture
def project(workspace):
    project = Project.objects.create(
        name="Website", identifier="SEC", workspace=workspace, network=0, guest_view_all_features=True
    )
    State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    return project


@pytest.fixture
def person(make_user, workspace, project):
    """`person(role)`: a signed-in client of somebody with that level in the project, or without membership."""

    def make(role=None, **kw):
        user = make_user(f"{uuid.uuid4().hex}@example.com")
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=15)
        if role:
            ProjectMember.objects.create(project=project, workspace=workspace, member=user, role=role, **kw)
        client = Client()
        client.force_login(user)
        client.user = user
        return client

    return make


@pytest.fixture
def item(project):
    return Issue.objects.create(name="Fix the login page", project=project, workspace=project.workspace)


def send(client, method, url, data=None):
    return getattr(client, method)(url, json.dumps(data or {}), content_type="application/json")


def test_a_member_reads_and_writes(person, project):
    member = person(15)
    url = f"{W}projects/{project.id}/issues/"
    assert send(member, "post", url, {"name": "New"}).status_code == 201
    assert member.get(url).json()["total_count"] == 1


def test_an_item_is_found_by_its_number(person, project, item):
    url = f"{W}work-items/sec-{item.sequence_id}/"
    assert person(15).get(url).json()["id"] == str(item.id)
    closed, missing = person(), f"{W}work-items/nope-1/"
    assert closed.get(url).status_code == 404
    assert closed.get(url).content == closed.get(missing).content


@pytest.mark.parametrize(
    "membership",
    [{"role": None}, {"role": 20, "is_active": False}, {"role": 20, "deleted_at": timezone.now()}],
    ids=["never a member", "inactive", "deleted"],
)
def test_a_closed_project_looks_like_one_that_does_not_exist(person, project, item, membership):
    client = person(**membership)
    for path in ("", "issues/", f"issues/{item.id}/", "pages/", "members/"):
        url, missing = (f"{W}projects/{project_id}/{path}" for project_id in (project.id, uuid.uuid4()))
        for call in (client.get, lambda url: send(client, "post" if path else "patch", url, {"name": "x"})):
            closed = call(url)
            assert closed.status_code == 404
            assert closed.content == call(missing).content


def test_a_project_of_another_workspace_address_is_closed(person, project):
    assert person(20).get(f"/api/workspaces/other/projects/{project.id}/issues/").status_code == 404


def test_a_deleted_project_is_closed(person, project):
    member = person(20)
    Project.objects.filter(id=project.id).update(deleted_at=timezone.now())
    assert member.get(f"{W}projects/{project.id}/issues/").status_code == 404


def test_a_queue_is_closed_to_its_own_members(person, project, answers):
    member = person(20)
    answers["is_queue_project"] = lambda project_id: project_id == project.id
    assert member.get(f"{W}projects/{project.id}/issues/").status_code == 404


def test_access_that_is_taken_away_is_gone_on_the_next_request(person, project):
    member = person(15)
    url = f"{W}projects/{project.id}/issues/"
    assert member.get(url).status_code == 200
    ProjectMember.objects.filter(member=member.user).update(is_active=False)
    assert member.get(url).status_code == 404


@pytest.mark.feature("access")
@pytest.mark.feature("access")
def test_a_viewer_changes_nothing(person, project, item):
    viewer, base = person(5), f"{W}projects/{project.id}/"
    assert viewer.get(f"{base}issues/{item.id}/").status_code == 200
    for path, data in {
        f"issues/{item.id}/reactions/": {"reaction": "128077"},
        "inbox-issues/": {"issue": {"name": "x"}},
        "issues/": {"name": "x"},
    }.items():
        response = send(viewer, "post", base + path, data)
        assert (response.status_code, response.json()["code"]) == (403, "read_only_role"), path
    attachments = f"/api/assets/v2/workspaces/northwind/projects/{project.id}/issues/{item.id}/attachments/"
    assert send(viewer, "post", attachments, {"name": "a.png", "type": "image/png", "size": 1}).status_code == 403
    comment = send(viewer, "post", f"{base}issues/{item.id}/comments/", {"comment_html": "<p>Hi</p>"})
    assert comment.status_code == 201, "a Reader comments"


def test_a_viewer_keeps_favourites_and_display_settings(person, project):
    viewer, base = person(5), f"{W}projects/{project.id}/"
    assert send(viewer, "post", f"{base}views/", {"name": "Mine", "filters": {}}).status_code == 201
    assert send(viewer, "post", f"{base}views/", {"name": "Everyone", "access": 1}).status_code == 403
    module = Module.objects.create(name="Launch", project=project, workspace=project.workspace)
    assert send(viewer, "post", f"{base}user-favorite-modules/", {"module": str(module.id)}).status_code == 204
    assert send(viewer, "patch", f"{base}user-properties/", {"display_filters": {}}).status_code < 300


@pytest.mark.parametrize(
    ("method", "path", "permission"),
    [
        ("patch", "", "project.manage"),
        ("delete", "", "project.delete"),
        ("post", "archive/", "project.manage"),
        ("delete", "bulk-delete-issues/", "project.manage"),
    ],
)
def test_managing_a_project_needs_the_permission_too(person, project, answers, item, method, path, permission):
    admin, url = person(20), f"{W}projects/{project.id}/{path}"
    body = {"name": "Renamed", "issue_ids": [str(item.id)]}
    refused = send(admin, method, url, body)
    assert (refused.status_code, refused.json()["code"]) == (403, "forbidden")

    asked = []
    answers["can"] = lambda *question: asked.append(question) or True
    assert send(admin, method, url, body).status_code < 300
    assert asked == [(admin.user.id, permission, {"project": project.id})]


@pytest.mark.feature("access")
@pytest.mark.parametrize("role", ["maintainer", "manager"])
def test_level_20_is_split_between_the_maintainer_and_the_manager(person, project, answers, item, role):
    """Design 6.6: both look after the project in Plane, and only a Manager deletes it."""
    answers["can"] = access.can
    them, base = person(20), f"{W}projects/{project.id}/"
    give(them.user, role, {"project": project.id})
    for method, path, body in (
        ("post", "states/", {"name": "Review", "group": "started", "color": "#123456"}),
        ("post", "issue-labels/", {"name": "Bug", "color": "#123456"}),
        ("patch", "", {"name": "Renamed"}),
        ("delete", "bulk-delete-issues/", {"issue_ids": [str(item.id)]}),
    ):
        response = send(them, method, base + path, body)
        assert response.status_code < 300, (path, response.content)
    deleted = send(them, "delete", base)
    assert deleted.status_code == (204 if role == "manager" else 403)
    assert Project.objects.filter(id=project.id).exists() == (role == "maintainer")


def test_a_list_keeps_no_cycles_and_no_modules(person, project, answers, workspace):
    answers["can"] = lambda *question: True
    with changes.change(workspace.owner) as ch:
        department = departments.create(ch, code="IT", name_en="IT")
    with changes.automatic():
        ProjectPlace.objects.create(project=project, department=department, kind=ProjectPlace.Kind.LIST)
    Project.objects.filter(id=project.id).update(cycle_view=False, module_view=False)
    body = {"name": "Renamed", "cycle_view": True, "module_view": True}
    assert send(person(20), "patch", f"{W}projects/{project.id}/", body).status_code == 200
    project.refresh_from_db()
    assert (project.name, project.cycle_view, project.module_view) == ("Renamed", False, False)


def test_a_project_manager_deletes_their_own_project(person, project, answers):
    answers["can"] = access.can
    manager, admin, url = person(20), person(20), f"{W}projects/{project.id}/"
    give(manager.user, "manager", {"project": project.id})
    give(admin.user, "editor", {"project": project.id})
    assert send(admin, "delete", url).status_code == 403, "the level in Plane is not enough"
    assert send(manager, "delete", url).status_code == 204
    assert not Project.objects.filter(id=project.id).exists()


class TestProjectsStaySecret:
    def test_an_update_cannot_open_one(self, person, project, answers):
        answers["can"] = lambda *question: True
        body = {"name": "Renamed", "network": 2, "guest_view_all_features": False}
        assert send(person(20), "patch", f"{W}projects/{project.id}/", body).status_code == 200
        project.refresh_from_db()
        assert (project.name, project.network, project.guest_view_all_features) == ("Renamed", 0, True)

    @pytest.mark.parametrize(
        ("body", "content_type", "status"),
        [
            ("name=x&network=2", "application/x-www-form-urlencoded", 422),
            ('[{"network": 2}]', "application/json", 422),
            ("{", "application/json", 422),
            # Read as UTF-7, "name" would end early and a key of its own would follow. Plane must see the text as it is.
            ('{"name": "x+ACI-,+ACI-network+ACI-:2,+ACI-a+ACI-:+ACI-"}', "application/json; charset=utf-7", 400),
        ],
    )
    def test_the_keys_cannot_be_hidden_in_another_format(self, person, project, answers, body, content_type, status):
        answers["can"] = lambda *question: True
        response = person(20).patch(f"{W}projects/{project.id}/", body, content_type=content_type)
        assert response.status_code == status, response.content
        project.refresh_from_db()
        assert project.network == 0
