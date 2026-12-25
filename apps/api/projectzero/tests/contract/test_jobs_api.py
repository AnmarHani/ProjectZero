# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from projectzero.core import i18n, jobs, jobs_views
from projectzero.core.job_models import Job, TaskFailure
from projectzero.core.mail_models import Email
from projectzero.core.models import BackupRun
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("jobs")]

FAILED = "jobs/failed/"
EXPORT = "plane.bgtasks.export_task.issue_export_task"


@pytest.fixture
def huda(workspace, make_user):
    person = make_user("huda@example.com")
    give(person, "admin", ORG)
    return person


@pytest.fixture
def call(huda):
    """Gives the parsed answer, and fails when something of the failed work is in it."""

    def run(method, url, status=200, by=huda):
        client = Client()
        client.force_login(by)
        answer = client.generic(method, f"/api/pz/{url}", "{}", content_type="application/json")
        assert answer.status_code == status, answer.content
        assert "MARKER" not in answer.content.decode()
        return answer.json()

    return run


@pytest.fixture
def broken(monkeypatch):
    """Jobs of the kind "note" fail until the list is emptied."""
    monkeypatch.setitem(jobs._handlers, "note", (lambda payload: errors and _raise(errors[0]), None))
    errors = [ConnectionRefusedError("MARKER 10.0.0.7")]
    return errors


def _raise(error):
    raise error


def fail(times=6, **kw):
    """A job that has failed this many times."""
    job_id = jobs.enqueue("note", {"to": "MARKER sara@example.com"}, **kw)
    for _ in range(times):
        Job.objects.filter(id=job_id).update(run_at=timezone.now())
        jobs.run_due()
    return str(job_id)


def test_a_failed_job_is_listed_and_runs_again(call, broken):
    job_id = fail()
    answer = call("GET", FAILED)
    [row] = answer["results"]
    failed_at = row.pop("failed_at")
    assert row == {
        "id": job_id,
        "source": "job",
        "kind": "note",
        "kind_label": "Other background work",
        "attempts": 6,
        "explanation": i18n.t("jobs.not_reachable", "en"),
        "can_retry": True,
    }
    assert answer["total"] == 1
    assert call("GET", "jobs/summary/") == {
        "failed": 1,
        "oldest_failed_at": failed_at,
        "failing_repeatedly": True,
        "waiting_since": None,
    }

    broken.clear()
    assert call("POST", f"{FAILED}{job_id}/retry/") == {"queued": 1}
    nothing = {"failed": 0, "oldest_failed_at": None, "failing_repeatedly": False, "waiting_since": None}
    assert call("GET", "jobs/summary/") == nothing
    jobs.run_due()
    assert Job.objects.get().state == Job.State.DONE
    call("POST", f"{FAILED}{job_id}/retry/", status=404)


def test_a_task_of_planes_cannot_be_retried(call, huda, make_user):
    long_ago = timezone.now() - timedelta(days=1)
    failure = TaskFailure.objects.create(task_name=EXPORT, error="DoesNotExist: MARKER", failed_at=long_ago)
    TaskFailure.objects.create(task_name="plane.bgtasks.new_task.new", error="KeyError: MARKER")
    newest, oldest = call("GET", FAILED)["results"]
    assert (newest["kind_label"], oldest["kind_label"]) == ("Other background work", "Export")
    assert (oldest["id"], oldest["source"], oldest["can_retry"]) == (str(failure.id), "task", False)
    assert oldest["explanation"] == (
        "What it was about no longer exists. It cannot be run again from here, because what it was given is not kept."
    )
    assert newest["explanation"].startswith(i18n.t("jobs.unknown", "en"))
    call("POST", f"{FAILED}{failure.id}/retry/", status=404)
    summary = call("GET", "jobs/summary/")
    assert summary["failed"] == 2 and summary["oldest_failed_at"] == oldest["failed_at"]
    assert summary["failing_repeatedly"] is False, "nothing would ever take the banner away"


@pytest.mark.feature("personal_tasks")
def test_a_private_job_is_only_a_reminder_to_self(call, broken, monkeypatch):
    job_id = fail(private=True)
    [row] = call("GET", FAILED)["results"]
    assert row.pop("failed_at")
    assert row == {
        "id": job_id,
        "source": "job",
        "kind": "reminder",
        "kind_label": "Reminder to self",
        "attempts": None,
        "explanation": None,
        "can_retry": True,
    }


def test_the_banner_shows_while_a_job_is_still_tried(call, broken):
    for times, shown in ((1, False), (2, True)):
        Job.objects.all().delete()
        fail(times)
        assert call("GET", "jobs/summary/")["failing_repeatedly"] is shown


def test_the_banner_says_when_nothing_works_on_the_jobs(call, broken):
    now = timezone.now()

    def since():
        at = call("GET", "jobs/summary/")["waiting_since"]
        return at and parse_datetime(at)

    due, _ = (jobs.enqueue("note", {}, run_at=now - timedelta(minutes=minutes)) for minutes in (12, 11))
    assert since() == now - timedelta(minutes=12)

    Job.objects.filter(id=due).update(state=Job.State.DONE, started_at=now - timedelta(minutes=9))
    assert since() is None, "it works, but has much to do"
    Job.objects.filter(id=due).update(started_at=now - timedelta(minutes=13))
    assert since() == now - timedelta(minutes=11)
    Job.objects.filter(state=Job.State.QUEUED).update(run_at=now - timedelta(minutes=9))
    assert since() is None, "it may still begin"


@pytest.mark.feature("notifications")
def test_a_failed_email_is_listed_once(call):
    """On the Email page, if it got as far as the mail server. Otherwise only this list knows of it."""
    email = Email.objects.create(
        recipient="sara@example.com", kind="notice", state=Email.State.FAILED, last_error_plain="unknown"
    )
    on_the_email_page, only_here = (
        Job.objects.create(kind="core.email", payload={"email": str(id)}, state=Job.State.FAILED, attempts=6)
        for id in (email.id, uuid.uuid4())
    )
    [row] = call("GET", FAILED)["results"]
    assert (row["id"], row["kind_label"]) == (str(only_here.id), "Email")
    call("POST", f"{FAILED}{on_the_email_page.id}/retry/", status=404)
    assert call("GET", "settings/email/failures/")["total"] == 1


def test_who_may_look_and_who_may_retry(call, make_user, broken):
    job_id = fail()
    sara, omar = make_user("sara@example.com"), make_user("omar@example.com")
    give(omar, ["org.jobs.read"], ORG)
    for url in (FAILED, "jobs/summary/", "backups/"):
        assert call("GET", url, status=403, by=sara)["code"] == "forbidden"
        call("GET", url, by=omar)
    assert call("GET", FAILED, by=omar)["results"][0]["can_retry"] is False
    for person in (sara, omar):
        call("POST", f"{FAILED}{job_id}/retry/", status=403, by=person)


@pytest.mark.parametrize("locale", i18n.LOCALES)
def test_every_kind_and_every_error_has_its_text(locale):
    texts = i18n.catalogue(locale, "jobs")
    assert set(jobs_views.MEANS.values()) <= texts.keys()
    assert {f"kind.{kind}" for kind in {*jobs_views.TASKS.values(), *jobs._handlers}} <= texts.keys()


# Backups


def backup(hours_ago, ok=True, kind="backup"):
    at = timezone.now() - timedelta(hours=hours_ago, minutes=1)
    return BackupRun.objects.create(kind=kind, started_at=at, finished_at=at, ok=ok, detail="MARKER")


@pytest.mark.feature("backup")
@pytest.mark.parametrize(
    "runs, target, warning",
    [
        ([], "s3://b", "stale"),
        ([(2, True)], "s3://b", None),
        ([(30, True)], "s3://b", "stale"),
        ([(30, True), (2, False)], "s3://b", "failed"),
        ([(2, False), (1, True)], "s3://b", None),
        ([(2, True)], "", "no_target"),
        ([(2, False)], "", "failed"),
    ],
)
def test_the_warning_about_backups(call, settings, runs, target, warning):
    settings.PZ_BACKUP_TARGET = target
    for hours_ago, ok in runs:
        backup(hours_ago, ok)
    answer = call("GET", "backups/")
    assert (answer["warning"], answer["target_set"]) == (warning, bool(target))
    if runs:
        hours_ago, ok = runs[-1]
        assert answer["last_backup"].items() >= {"ok": ok, "age_hours": hours_ago}.items()
    else:
        assert answer["last_backup"] is None
    assert "s3" not in json.dumps(answer)


@pytest.mark.feature("backup")
@pytest.mark.parametrize("encrypted", [True, False])
def test_it_says_whether_the_copy_off_the_server_is_encrypted(call, settings, encrypted):
    settings.PZ_BACKUP_ENCRYPTED = encrypted
    assert call("GET", "backups/")["encrypted"] is encrypted


@pytest.mark.feature("backup")
def test_a_restore_test_is_no_backup(call):
    run = backup(50, kind="restore_test")
    answer = call("GET", "backups/")
    assert answer["last_backup"] is None
    finished_at = run.finished_at.isoformat().replace("+00:00", "Z")
    assert answer["last_restore_test"] == {"finished_at": finished_at, "ok": True, "age_hours": 50}
