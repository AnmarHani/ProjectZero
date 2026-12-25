# SPDX-License-Identifier: AGPL-3.0-only

import smtplib
import socket
import ssl
from email import message_from_bytes, policy

import pytest
from django.core.mail import EmailMultiAlternatives, get_connection, send_mail
from django.utils import timezone

from projectzero.core import i18n, jobs, mail
from projectzero.core.job_models import Job
from projectzero.core.mail.explain import explain
from projectzero.core.mail_models import Email
from plane.license.models import InstanceConfiguration

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("email")]

READER = "reader@example.com"
PROJECT = {"inviter_first_name": "Sara", "project_name": "Website", "project_url": "https://desk.example.com/open"}


class Relay:
    """Takes the place of a mail server. `refuse[step]` makes that step fail."""

    def __init__(self):
        self.sent, self.refuse, self.timeouts = [], {}, []

    def __call__(self, host, port, timeout=None, **kw):
        self.timeouts.append(timeout)
        self._step("connect")
        return self

    def _step(self, name):
        if name in self.refuse:
            raise self.refuse[name]

    def starttls(self, **kw):
        self._step("starttls")

    def login(self, user, password):
        self._step("login")

    def sendmail(self, sender, recipients, raw):
        self._step("sendmail")
        self.sent.append((sender, recipients, message_from_bytes(raw, policy=policy.default)))

    def quit(self):
        pass

    def close(self):
        pass


@pytest.fixture
def relay(monkeypatch, settings):
    settings.EMAIL_BACKEND = "projectzero.core.mail.backend.EmailBackend"
    relay = Relay()
    monkeypatch.setattr(smtplib, "SMTP", relay)
    configure(EMAIL_HOST="relay.example.com", EMAIL_HOST_USER="desk", EMAIL_FROM="Team Plane <desk@example.com>")
    return relay


def configure(**values):
    for key, value in values.items():
        InstanceConfiguration.objects.update_or_create(key=key, defaults={"value": value, "is_encrypted": False})


def plane_sends(subject="Welcome to Plane", html=None):
    """What every email task of Plane does."""
    connection = get_connection(host="relay.example.com", port=587, username="desk", password="pw", use_tls=True)
    message = EmailMultiAlternatives(
        subject, "Open https://desk.example.com/secret", "Plane <desk@example.com>", [READER]
    )
    message.connection = connection
    if html:
        message.attach_alternative(html, "text/html")
    return message.send()


def run_jobs_now():
    Job.objects.filter(state=Job.State.QUEUED).update(run_at=timezone.now())
    jobs.run_due()


def test_an_email_of_planes_leaves_a_record_without_its_text(relay):
    assert plane_sends() == 1
    email = Email.objects.get()
    assert (email.state, email.recipient, email.message, email.attempts) == ("sent", READER, "", 1)
    assert email.sent_at
    sender, recipients, message = relay.sent[0]
    assert (sender, recipients) == ("desk@example.com", [READER])
    assert message["From"] == "ProjectZero <desk@example.com>"
    assert message["Subject"] == "Welcome to ProjectZero"
    assert relay.timeouts == [30]


def test_djangos_own_function_passes_here_too(relay):
    send_mail("Hello", "Text", "desk@example.com", [READER], connection=mail.relay())
    assert Email.objects.get().state == "sent"


def test_the_heading_is_the_subject_in_the_readers_language(relay, make_user):
    make_user(READER, language="ar")
    mail.send(READER, "project.added", "notifications/project_addition", PROJECT)
    run_jobs_now()
    message = relay.sent[0][2]
    assert message["Subject"] == i18n.t("emails.added_title", "ar", project="Website")
    assert "https://desk.example.com/open" in message.get_body(("plain",)).get_content()
    email = Email.objects.get()
    assert (email.kind, email.recipient, email.state, email.message) == ("project.added", READER, "sent", "")


def test_a_refused_login_is_explained_in_both_languages(relay):
    relay.refuse["login"] = smtplib.SMTPAuthenticationError(535, b"5.7.8 Bad credentials")
    with pytest.raises(smtplib.SMTPAuthenticationError):
        plane_sends()
    email = Email.objects.get()
    assert (email.state, email.last_error_raw) == ("failed", "535 5.7.8 Bad credentials")
    assert i18n.t(f"mail.{email.last_error_plain}", "en").startswith("The mail server refused the sign-in.")
    assert i18n.t(f"mail.{email.last_error_plain}", "ar").startswith("رفض خادم البريد تسجيل الدخول.")


def test_planes_failed_email_is_kept_unreadable_and_sent_later(relay):
    relay.refuse["sendmail"] = smtplib.SMTPServerDisconnected("gone")
    with pytest.raises(smtplib.SMTPServerDisconnected):
        plane_sends()
    kept = Email.objects.get().message
    assert kept and "secret" not in kept

    relay.refuse.clear()
    run_jobs_now()
    email = Email.objects.get()
    assert (email.state, email.message, email.attempts, email.last_error_plain) == ("sent", "", 2, "")
    assert relay.sent[0][1] == [READER]
    assert "https://desk.example.com/secret" in relay.sent[0][2].get_content()
    run_jobs_now()
    assert len(relay.sent) == 1


def test_our_failed_email_is_tried_again_under_the_same_record(relay):
    relay.refuse["connect"] = ConnectionRefusedError()
    mail.send(READER, "project.added", "notifications/project_addition", PROJECT)
    run_jobs_now()
    email = Email.objects.get()
    assert (email.state, email.last_error_plain, email.message) == ("failed", "connection_refused", "")

    relay.refuse.clear()
    run_jobs_now()
    email = Email.objects.get()
    assert (email.state, email.attempts) == ("sent", 2)


def test_updates_with_one_key_become_one_email(relay, monkeypatch):
    shown = []
    monkeypatch.setattr(mail, "render_to_string", lambda name, context: shown.append(context) or "<h1>IT-142</h1>")
    send = lambda n: mail.send(READER, "update", "any", {"updates": [n], "latest": n}, dedupe_key="IT-142:reader")  # noqa: E731

    send(1)
    jobs.run_due()
    assert shown == []
    send(2)
    run_jobs_now()
    send(3)
    run_jobs_now()

    assert [(context["updates"], context["latest"]) for context in shown] == [([1, 2], 2), ([3], 3)]
    assert Email.objects.filter(state="sent").count() == 2


def test_a_secret_is_made_at_each_attempt_and_never_stored(relay, monkeypatch):
    monkeypatch.setattr(mail, "_builders", {})
    secrets = iter(["first-secret", "second-secret"])
    mail.register_builder("invitation", lambda context: {**PROJECT, "project_url": f"https://x.test/{next(secrets)}"})
    stored = lambda: str([*Email.objects.values(), *Job.objects.values()])  # noqa: E731

    relay.refuse["sendmail"] = smtplib.SMTPServerDisconnected("gone")
    mail.send(READER, "invitation", "notifications/project_addition", {"invitation": "7"})
    run_jobs_now()
    assert "secret" not in stored()
    relay.refuse.clear()
    run_jobs_now()
    assert "secret" not in stored()
    assert "second-secret" in relay.sent[0][2].get_body(("plain",)).get_content()


def test_a_builder_can_stop_an_email(relay, monkeypatch):
    monkeypatch.setattr(mail, "_builders", {"update": lambda context: None})
    mail.send(READER, "update", "notifications/project_addition", PROJECT)
    run_jobs_now()
    assert relay.sent == [] and not Email.objects.exists()


@pytest.mark.parametrize("fails", [False, True])
def test_an_email_about_a_personal_task_is_listed_without_its_reader(relay, fails):
    if fails:
        relay.refuse["sendmail"] = smtplib.SMTPRecipientsRefused({READER: (550, f"{READER} is unknown".encode())})
    mail.send(READER, "reminder", "notifications/project_addition", PROJECT, private=True)
    run_jobs_now()
    email = Email.objects.get()
    assert (email.private, email.recipient, email.state) == (True, "", "failed" if fails else "sent")
    assert READER not in str(Email.objects.values()) and READER not in Job.objects.get().last_error


def test_an_unreadable_password_and_a_missing_relay_are_named(relay):
    InstanceConfiguration.objects.update_or_create(
        key="EMAIL_HOST_PASSWORD", defaults={"value": "from another key", "is_encrypted": True}
    )
    mail.send(READER, "a", "test_email", {})
    run_jobs_now()
    assert Email.objects.get().last_error_plain == "email_password_unreadable"

    configure(EMAIL_HOST="")
    run_jobs_now()
    assert Email.objects.get().last_error_plain == "email_not_set_up"


@pytest.mark.parametrize(
    ("error", "key"),
    [
        (smtplib.SMTPNotSupportedError("STARTTLS extension not supported by server."), "tls_not_offered"),
        (smtplib.SMTPNotSupportedError("SMTP AUTH extension not supported by server."), "login_not_offered"),
        (smtplib.SMTPSenderRefused(530, b"Authentication required", "a@b.c"), "login_needed"),
        (smtplib.SMTPSenderRefused(553, b"Not yours", "a@b.c"), "sender_refused"),
        (smtplib.SMTPRecipientsRefused({}), "recipient_refused"),
        (smtplib.SMTPDataError(554, b"Spam"), "message_refused"),
        (smtplib.SMTPConnectError(421, b"Busy"), "not_an_email_server"),
        (ssl.SSLCertVerificationError(), "tls_failed"),
        (socket.gaierror(), "server_not_found"),
        (TimeoutError(), "timeout"),
        (OSError("No route to host"), "not_reachable"),
        (ValueError(), "unknown"),
    ],
)
def test_every_failure_has_an_explanation(error, key):
    assert explain(error) == key
    assert i18n.t(f"mail.{key}", "en") and i18n.t(f"mail.{key}", "ar")
