# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from django.db import transaction
from django.test import Client

from projectzero.core import audit, hooks
from projectzero.core.after_commit import tasks_after_commit
from projectzero.core.audit_models import AuditEntry
from projectzero.org.gate.audit_actions import DESCRIBE
from projectzero.org.gate.decisions import DECISIONS
from plane.celery import app
from plane.db.models import ExporterHistory, Intake, IntakeIssue, Issue, Project, ProjectMember, State, WorkspaceMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("audit")]

MARKER = "Salary of the new director"
JSON = {"content_type": "application/json"}


@pytest.fixture(autouse=True)
def allowed(monkeypatch):
    monkeypatch.setitem(hooks._hooks, "can", lambda user_id, permission, place: True)


@pytest.fixture
def sent(monkeypatch):
    """The names of the tasks given to the broker."""
    names = []
    monkeypatch.setattr(app, "send_task", lambda name, *args, **kw: names.append(name))
    return names


@pytest.fixture
def project(workspace):
    project = Project.objects.create(name=MARKER, identifier="WEB", workspace=workspace, network=0)
    State.objects.create(name="Todo", project=project, default=True)
    return project


@pytest.fixture
def sara(project, make_user, workspace):
    sara = make_user("sara@example.com", first_name="Sara")
    WorkspaceMember.objects.create(workspace=workspace, member=sara, role=15)
    ProjectMember.objects.create(project=project, member=sara, role=20)
    return sara


@pytest.fixture
def client(sara):
    client = Client(raise_request_exception=False, REMOTE_ADDR="203.0.113.9")
    client.force_login(sara)
    return client


@pytest.fixture
def item(project):
    return Issue.objects.create(name=MARKER, description_html=f"<p>{MARKER}</p>", project=project)


@pytest.fixture
def url(project):
    return f"/api/workspaces/northwind/projects/{project.id}/"


def entries():
    rows = list(AuditEntry.objects.order_by("target_ref").values())
    assert MARKER not in str(rows)
    return rows


def test_deleting_a_work_item_is_recorded_without_its_title(client, sara, project, item, url):
    assert client.delete(f"{url}issues/{item.id}/").status_code == 204
    (entry,) = entries()
    assert (entry["action"], entry["target_id"]) == ("work_item.deleted", str(item.id))
    assert entry["target_ref"] == f"WEB-{item.sequence_id}"
    assert (entry["actor_id"], entry["actor_name"], entry["ip"]) == (sara.id, sara.display_name, "203.0.113.9")
    assert entry["project_id"] == project.id


def test_each_item_of_a_bulk_deletion_is_recorded(client, project, item, url):
    other, kept = (Issue.objects.create(name="x", project=project) for _ in range(2))
    gone = Issue.objects.create(name="x", project=project)
    Issue.objects.filter(pk=gone.pk).delete()
    body = {"issue_ids": [str(item.id), str(other.id), str(gone.id)]}
    assert client.delete(f"{url}bulk-delete-issues/", body, **JSON).status_code == 200
    assert {entry["target_id"] for entry in entries()} == {str(item.id), str(other.id)}


@pytest.mark.parametrize(("status", "recorded"), [(0, 1), (1, 0)])
def test_deleting_an_intake_entry_is_recorded_when_the_item_goes_too(client, project, item, url, status, recorded):
    intake = Intake.objects.create(name="Intake", project=project, is_default=True)
    IntakeIssue.objects.create(intake=intake, issue=item, project=project, status=status)
    assert client.delete(f"{url}inbox-issues/{item.id}/").status_code == 204
    assert len(entries()) == recorded


def test_deleting_a_project_is_recorded(client, project, url):
    assert client.delete(url).status_code == 204
    (entry,) = entries()
    assert (entry["action"], entry["target_ref"], entry["project_id"]) == ("project.deleted", "WEB", project.id)


def test_changed_settings_are_recorded_by_name_only(client, url):
    body = {"name": f"{MARKER} 2", "cycle_view": True, "module_view": False}
    assert client.patch(url, body, **JSON).status_code == 200
    (entry,) = entries()
    assert (entry["action"], entry["after"]) == ("project.settings_changed", {"settings": ["cycle_view", "name"]})
    assert client.patch(url, {"cycle_view": True}, **JSON).status_code == 200
    assert len(entries()) == 1, "Nothing changed the second time"


def test_asking_for_an_export_is_recorded(client, project, sara):
    body = {"provider": "csv", "project": [str(project.id)]}
    assert client.post("/api/workspaces/northwind/export-issues/", body, **JSON).status_code == 200
    (entry,) = entries()
    assert (entry["action"], entry["target_id"]) == ("export.requested", str(ExporterHistory.objects.get().id))
    assert entry["after"] == {"format": "csv", "projects": [str(project.id)]}


def test_without_an_entry_there_is_no_change(client, item, url, sent, monkeypatch, django_capture_on_commit_callbacks):
    def fail(*args, **kwargs):
        raise RuntimeError("the log is full")

    monkeypatch.setattr(audit, "record", fail)
    with django_capture_on_commit_callbacks(execute=True):
        assert client.delete(f"{url}issues/{item.id}/").status_code == 500
    assert Issue.objects.filter(pk=item.pk).exists()
    assert sent == [], "The clean-up after a deletion that did not happen"


def test_a_refused_change_is_not_recorded(client, project, item, url):
    ProjectMember.objects.update(role=15)
    assert client.delete(f"{url}issues/{item.id}/").status_code == 403
    assert client.post("/api/workspaces/northwind/export-issues/", {"provider": "exe"}, **JSON).status_code == 400
    assert entries() == []


def test_planes_tasks_wait_until_the_change_is_saved(client, item, url, sent, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=False) as waiting:
        assert client.delete(f"{url}issues/{item.id}/").status_code == 204
        assert sent == []
    for send in waiting:
        send()
    assert "plane.bgtasks.deletion_task.soft_delete_related_objects" in sent


def test_other_tasks_are_sent_at_once(sent):
    from plane.bgtasks.deletion_task import soft_delete_related_objects

    with transaction.atomic():
        with tasks_after_commit():
            pass
        soft_delete_related_objects.delay("db", "issue", "1")
        assert len(sent) == 1


@pytest.mark.feature("ai_tasks")
def test_the_ai_mark_is_refused_where_it_is_not_allowed(client, item, url, monkeypatch):
    marked = {"HTTP_X_PZ_AI_ASSISTED": "1"}
    response = client.delete(f"{url}issues/{item.id}/", **marked)
    assert (response.status_code, response.json()["code"]) == (400, "ai_header_not_allowed")
    assert Issue.objects.filter(pk=item.pk).exists()

    route = "api/workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:pk>/"
    allowed = DECISIONS[route]["DELETE"]._replace(ai_assisted=True)
    monkeypatch.setitem(DECISIONS, route, {**DECISIONS[route], "DELETE": allowed})
    assert client.delete(f"{url}issues/{item.id}/", **marked).status_code == 204
    assert entries()[0]["ai_assisted"] is True


def test_every_mark_in_the_decisions_is_a_known_action():
    marks = {decision.audit for by_method in DECISIONS.values() for decision in by_method.values()} - {None}
    assert marks == set(DESCRIBE) and marks <= set(audit.ACTIONS)
