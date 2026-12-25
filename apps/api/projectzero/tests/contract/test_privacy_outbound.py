# SPDX-License-Identifier: AGPL-3.0-only

import socket

import httpx
import pytest
import requests
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
from django_celery_beat.models import IntervalSchedule, PeriodicTask

from projectzero.core import hooks, jobs, privacy
from projectzero.core.models import OrgSettings
from projectzero.org import server_tasks
from projectzero.org.server import releases
from plane.celery import app
from plane.db.models import Issue, IssueLink, Project, ProjectMember, State
from plane.license.models import Instance

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("privacy")]

INSTANCE = "/api/instances/"


@pytest.fixture
def offline(monkeypatch):
    """Any call to another site fails the test, even where Plane catches the error."""
    calls = []

    def refuse(*args, **kwargs):
        calls.append(args)
        raise OSError("offline")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(requests.Session, "request", refuse)
    yield
    assert calls == []


def test_the_silenced_task_does_nothing(offline):
    from plane.bgtasks.work_item_link_task import crawl_work_item_link_title

    assert crawl_work_item_link_title.apply(args=("1", "https://example.com")).get() is None


def test_a_link_keeps_the_title_the_person_typed(offline, workspace, make_user, monkeypatch):
    sara = make_user("sara@example.com")
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    ProjectMember.objects.create(project=project, member=sara, role=15)
    State.objects.create(name="Todo", project=project, default=True)
    issue = Issue.objects.create(name="Launch", project=project)
    monkeypatch.setattr(app.conf, "task_always_eager", True)
    client = Client()
    client.force_login(sara)
    url = f"/api/workspaces/northwind/projects/{project.id}/issues/{issue.id}/issue-links/"
    body = {"url": "https://example.com/plan", "title": "The plan"}
    assert client.post(url, body, content_type="application/json").status_code == 201
    link = IssueLink.objects.get()
    assert (link.title, link.metadata) == ("The plan", {})


def test_starting_the_server_asks_nobody_for_a_newer_version(offline, monkeypatch):
    monkeypatch.setattr(app.conf, "task_always_eager", True)
    monkeypatch.setenv("APP_VERSION", "v1.5.2")
    for _ in range(2):  # the first start, and every later one
        call_command("register_instance", "local")
        instance = Instance.objects.get()
        assert (instance.latest_version, instance.is_telemetry_enabled) == ("1.5.2", False)
        Instance.objects.update(is_telemetry_enabled=True)


def test_nobody_is_asked_for_a_release_until_an_admin_wants_it(offline, monkeypatch):
    asked = []
    monkeypatch.setattr(releases, "transport", httpx.MockTransport(asked.append))
    monkeypatch.setattr(app.conf, "task_always_eager", True)
    server_tasks.check_releases.delay()
    jobs.run_due()
    assert asked == [] and not OrgSettings.get().check_releases


def test_the_schedule_of_an_earlier_release_is_removed():
    interval = IntervalSchedule.objects.create(every=6, period="hours")
    task = "plane.license.bgtasks.telemetry_metrics.push_instance_metrics"
    PeriodicTask.objects.create(name=privacy.METRICS_ENTRY, task=task, interval=interval)
    Instance.objects.create(instance_name="x", instance_id="x", current_version="1", last_checked_at=timezone.now())
    privacy.after_migrate()
    assert not PeriodicTask.objects.filter(name=privacy.METRICS_ENTRY).exists()
    assert not Instance.objects.get().is_telemetry_enabled


def test_visitors_do_not_learn_about_the_installation(console):
    Instance.objects.update(whitelist_emails="boss@example.com", instance_id="secret-id", current_version="9.9.9")
    for client in (Client(), console["person"]):
        response = client.get(INSTANCE)
        assert response.json()["instance"] == {"is_setup_done": True, "workspaces_exist": False, "needs_setup": False}
        assert not any(text in response.content.decode() for text in ("boss@", "secret-id", "9.9.9", "admin@"))

    # Asked after the visitors, so this also shows that no answer is kept for the next caller.
    assert console["admin"].get(INSTANCE).json()["instance"]["instance_id"] == "secret-id"
    assert "secret-id" not in Client().get(INSTANCE).content.decode()


def test_only_an_admin_changes_the_installation(console):
    body = {"instance_name": "Northwind"}
    assert Client().patch(INSTANCE, body, content_type="application/json").status_code in (401, 403)
    assert console["person"].patch(INSTANCE, body, content_type="application/json").status_code == 403
    assert Instance.objects.get().instance_name == "x"
    assert console["admin"].patch(INSTANCE, body, content_type="application/json").status_code == 200
    assert Instance.objects.get().instance_name == "Northwind"


def test_an_installation_without_a_record_still_answers():
    assert Client().get(INSTANCE).json() == {"is_activated": False, "is_setup_done": False}


def test_the_screens_learn_whether_there_is_ai_help(console, monkeypatch):
    assert Client().get(INSTANCE).json()["config"]["has_llm_configured"] is False
    monkeypatch.setitem(hooks._hooks, "ai_configured", lambda: True)
    assert Client().get(INSTANCE).json()["config"]["has_llm_configured"] is True
