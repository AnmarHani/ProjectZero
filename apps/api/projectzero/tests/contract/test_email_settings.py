# SPDX-License-Identifier: AGPL-3.0-only

import json
import smtplib

import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import i18n, jobs, mail, secrets
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.mail_models import Email
from projectzero.tests.give import ORG, give
from projectzero.tests.unit.test_mail import PROJECT, READER, configure, plane_sends, relay, run_jobs_now  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("email")]

URL = "/api/pz/settings/email/"
SETTINGS = {
    "host": "relay.example.com",
    "port": 587,
    "security": "tls",
    "username": "desk",
    "from_address": "desk@example.com",
}


@pytest.fixture(autouse=True)
def nothing_set(db):
    """Without a row, Plane takes the values from the server's environment."""
    configure(EMAIL_HOST="", EMAIL_FROM="")


@pytest.fixture
def huda(workspace, make_user):
    person = make_user("huda@example.com", first_name="Huda")
    give(person, "admin", ORG)
    return person


@pytest.fixture
def call(huda):
    """Gives the parsed answer, and fails when the password is in it."""
    client = Client()
    client.force_login(huda)

    def run(method, url="", body=None, status=200):
        answer = client.generic(method, URL + url, json.dumps(body or {}), content_type="application/json")
        assert answer.status_code == status, answer.content
        assert "MARKER" not in answer.content.decode()
        return answer.json()

    return run


def test_only_who_manages_email_opens_it(workspace, make_user):
    client = Client()
    client.force_login(make_user("sara@example.com"))
    one = "failures/5f7c1f9e-0000-4000-8000-000000000000/retry/"
    calls = [("GET", ""), ("PUT", ""), ("POST", "test/"), ("GET", "failures/"), ("POST", one)]
    for method, url in [*calls, ("POST", "failures/retry-all/")]:
        assert client.generic(method, URL + url, "{}", content_type="application/json").status_code == 403, url


@pytest.mark.feature("email")
def test_the_settings_are_saved_and_the_password_is_never_shown(call):
    assert call("GET")["enabled"] is False
    saved = call("PUT", body={**SETTINGS, "password": "MARKER 1"})
    assert saved == {
        **SETTINGS,
        "enabled": True,
        "password_set": True,
        "password_required": False,
        "last_test": None,
        "fixed_by": {},
    }
    assert call("GET") == saved
    assert secrets.get_value("EMAIL_HOST_PASSWORD") == "MARKER 1"
    assert mail.relay().use_tls and not mail.relay().use_ssl

    entry = AuditEntry.objects.get(action="email.settings_changed")
    assert entry.after["EMAIL_HOST"] == "relay.example.com" and "EMAIL_HOST_PASSWORD" in entry.after["keys"]
    assert "MARKER" not in str([entry.before, entry.after])


@pytest.mark.feature("email")
@pytest.mark.parametrize("change", [{"host": "other.example.com"}, {"port": 2525}, {"security": "ssl"}])
def test_the_password_goes_to_no_other_server(call, change):
    call("PUT", body={**SETTINGS, "password": "MARKER"})
    assert call("PUT", body={**SETTINGS, "from_address": "it@example.com"})["password_set"]
    after = call("PUT", body={**SETTINGS, **change})
    assert (after["password_set"], after["password_required"]) == (False, True)
    assert secrets.get_value("EMAIL_HOST_PASSWORD") == ""


def test_without_a_host_email_is_off(call):
    call("PUT", body=SETTINGS)
    assert not call("PUT", body={**SETTINGS, "host": "", "from_address": ""})["enabled"]


@pytest.mark.parametrize(
    "field, value, code",
    [
        ("host", "smtp://relay.example.com", "invalid"),
        ("host", "relay.example.com\r\nX", "invalid"),
        ("port", 70000, "max_value"),
        ("security", "maybe", "invalid_choice"),
        ("from_address", "", "required"),
        ("from_address", "IT <desk@example.com>", "invalid"),
    ],
)
def test_what_is_not_accepted(call, field, value, code):
    assert call("PUT", body={**SETTINGS, field: value}, status=422)["details"]["fields"] == {field: [code]}
    assert call("GET")["enabled"] is False


def test_what_the_file_on_the_server_decides_is_shown_and_locked(call, settings, monkeypatch):
    call("PUT", body={**SETTINGS, "password": "MARKER 1"})
    monkeypatch.setenv("EMAIL_HOST", "file.example.com")
    monkeypatch.setenv("EMAIL_FROM", "file@example.com")
    assert call("GET")["host"] == SETTINGS["host"], "the page decides, whatever the file says"
    settings.SKIP_ENV_VAR = False
    shown = call("GET")
    assert (shown["host"], shown["from_address"], shown["password_set"]) == (
        "file.example.com",
        "file@example.com",
        False,
    )
    assert shown["fixed_by"]["host"] == "EMAIL_HOST" and set(shown["fixed_by"]) == {*SETTINGS, "password"}
    assert call("PUT", body=SETTINGS, status=409)["code"] == "fixed_by_file"


# The test email


@pytest.mark.feature("email")
def test_a_test_email_arrives(call, relay):  # noqa: F811
    report = call("POST", "test/", {"to": "huda@example.com"})
    assert (report["ok"], report["explanation"], report["relay_reply"]) == (True, None, "")
    sender, recipients, message = relay.sent[0]
    assert (sender, recipients) == ("desk@example.com", ["huda@example.com"])
    assert message["Subject"] == i18n.t("emails.test_title", "en")
    assert relay.timeouts == [20]
    assert call("GET")["last_test"] == report
    call("PUT", body={**SETTINGS, "port": 25})
    assert call("GET")["last_test"] is None, "it was about other settings"
    assert call("POST", "test/", {"to": "huda@example.com"})["ok"]
    assert call("GET")["last_test"]["ok"]


@pytest.mark.feature("email")
def test_a_refusal_is_explained_with_the_relays_own_words(call, relay, huda):  # noqa: F811
    huda.profile.language = "ar"
    huda.profile.save()
    call("PUT", body={**SETTINGS, "password": "wrong"})
    relay.refuse["login"] = smtplib.SMTPAuthenticationError(535, b"5.7.8 Bad credentials " + b"x" * 400)
    report = call("POST", "test/", {"to": "huda@example.com"})
    assert (report["ok"], report["explanation"]) == (False, i18n.t("mail.login_refused", "ar"))
    assert len(report["relay_reply"]) == 300
    assert call("GET", "failures/") == {"results": [], "total": 0}


def test_a_test_without_a_relay_says_so(call, relay):  # noqa: F811
    configure(EMAIL_HOST="")
    report = call("POST", "test/", {"to": "huda@example.com"})
    assert report["explanation"] == i18n.t("mail.email_not_set_up", "en")


# The emails that were not delivered


@pytest.fixture
def failed(relay):  # noqa: F811
    """One of Plane's, one of ours and one about a personal task. The relay takes emails again afterwards."""
    relay.refuse["connect"] = ConnectionRefusedError()
    with pytest.raises(ConnectionRefusedError):
        plane_sends(subject="MARKER subject")
    mail.send("omar@example.com", "sample", "notifications/project_addition", PROJECT)
    mail.send("lina@example.com", "due", "notifications/project_addition", PROJECT, private=True)
    jobs.run_due()
    relay.refuse.clear()
    return {email.kind: email for email in Email.objects.all()}


@pytest.mark.feature("email")
def test_the_list_says_who_got_nothing_and_why(call, failed):
    answer = call("GET", "failures/")
    rows = {row["kind"]: row for row in answer["results"]}
    assert answer["total"] == 3 and rows.keys() == {"plane", "sample", "reminder"}
    assert (rows["plane"]["recipient"], rows["plane"]["attempts"]) == (READER, 1)
    assert rows["reminder"]["recipient"] == "", "nobody learns who has personal tasks"
    assert "lina" not in json.dumps(answer) and PROJECT["project_name"] not in json.dumps(answer)
    for row in rows.values():
        assert row["reason"] == i18n.t("mail.connection_refused", "en")
        assert row["next_attempt_at"]


@pytest.mark.feature("email")
def test_one_is_sent_again_at_once(call, failed, relay):  # noqa: F811
    one = f"failures/{failed['sample'].id}/retry/"
    assert call("POST", one) == {"queued": 1}
    assert call("GET", "failures/")["total"] == 2
    jobs.run_due()
    assert [recipients for _, recipients, _ in relay.sent] == [["omar@example.com"]]
    call("POST", one, status=404)


@pytest.mark.feature("email")
def test_all_are_sent_again_also_those_that_had_given_up(call, failed, relay):  # noqa: F811
    Job.objects.filter(payload__email=str(failed["plane"].id)).update(state="failed", attempts=6)
    assert call("POST", "failures/retry-all/") == {"queued": 3}
    jobs.run_due()
    assert len(relay.sent) == 3
    assert call("GET", "failures/")["total"] == 0


def test_one_that_fails_again_is_back_in_the_list(call, failed, relay):  # noqa: F811
    relay.refuse["connect"] = TimeoutError()
    call("POST", "failures/retry-all/")
    jobs.run_due()
    rows = call("GET", "failures/")["results"]
    assert {row["attempts"] for row in rows} == {2}
    assert rows[0]["reason"] == i18n.t("mail.timeout", "en")


def test_a_retry_that_cannot_work_is_refused(call, failed):
    configure(EMAIL_HOST="")
    assert call("POST", "failures/retry-all/", status=409)["code"] == "email_not_set_up"
    assert call("GET", "failures/")["total"] == 3
    assert Job.objects.filter(run_at__gt=timezone.now()).count() == 3
