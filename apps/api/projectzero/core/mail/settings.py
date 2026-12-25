# SPDX-License-Identifier: AGPL-3.0-only

"""What an org admin sets about the email relay, and the emails it did not take. The password is never shown."""

import json

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from projectzero.core import audit, i18n, jobs, mail, secrets
from projectzero.core.job_models import Job
from projectzero.core.mail.explain import explain, reply
from projectzero.core.mail_models import Email
from plane.license.models import InstanceConfiguration
from plane.license.utils.instance_value import get_email_configuration
from plane.utils.email import generate_plain_text_from_html

PASSWORD = "EMAIL_HOST_PASSWORD"
LAST_TEST = "EMAIL_LAST_TEST"
SHOWN = (
    "EMAIL_HOST",
    "EMAIL_PORT",
    "EMAIL_HOST_USER",
    "EMAIL_USE_TLS",
    "EMAIL_USE_SSL",
    "EMAIL_FROM",
    "ENABLE_SMTP",
)
# Field of the page -> the variable that decides it, where the file on the server does.
VARIABLES = {
    "host": "EMAIL_HOST",
    "port": "EMAIL_PORT",
    "security": "EMAIL_USE_TLS, EMAIL_USE_SSL",
    "username": "EMAIL_HOST_USER",
    "password": PASSWORD,
    "from_address": "EMAIL_FROM",
}
TEST = "test"
TEST_SECONDS = 20

audit.register_action("email.settings_changed", "instance", keys=("keys", *SHOWN))


def shown(locale):
    host, username, password, port, tls, ssl, sender = get_email_configuration()
    fixed_by = secrets.fixed_by(**VARIABLES)
    password_set = bool(password) if fixed_by else secrets.is_set(PASSWORD)
    return {
        "enabled": bool(host),
        "host": host or "",
        "port": int(port or 587),
        "security": "ssl" if ssl == "1" else "tls" if tls == "1" else "none",
        "username": username or "",
        # Not from the configuration: without a sender address, that one answers with Plane's.
        "from_address": sender if fixed_by else secrets.get_value("EMAIL_FROM"),
        "password_set": password_set,
        "password_required": bool(host and username) and not password_set,
        "last_test": _last_test(locale),
        "fixed_by": fixed_by,
    }


def save(actor, *, host, port, security, username, from_address, password=""):
    """Without a `password` the stored one stays, unless it was for another server. Without a `host`, email is off."""
    secrets.refuse_fixed()
    before = {key: secrets.get_value(key) for key in SHOWN}
    values = {
        "EMAIL_HOST": host,
        "EMAIL_PORT": str(port),
        "EMAIL_HOST_USER": username,
        "EMAIL_USE_TLS": "1" if security == "tls" else "0",
        "EMAIL_USE_SSL": "1" if security == "ssl" else "0",
        "EMAIL_FROM": from_address,
        "ENABLE_SMTP": "1" if host else "0",
    }
    secrets.set_values(actor, {**values, PASSWORD: password}, action="email.settings_changed")
    if password or values != before:
        # Emptied, not deleted: Plane keeps deleted rows, and the key could not be used again.
        InstanceConfiguration.objects.filter(key=LAST_TEST).update(value="")


def test(to, locale):
    """Send one email through the saved settings and say how it went."""
    html = render_to_string("emails/test_email.html", {"email": to, "locale": locale})
    message = EmailMultiAlternatives(
        "",
        generate_plain_text_from_html(html),
        get_email_configuration()[-1],
        [to],
        connection=mail.relay(TEST_SECONDS),
    )
    message.attach_alternative(html, "text/html")
    message.pz_email = Email.objects.create(recipient=to, kind=TEST, locale=locale)
    report = {"ok": True, "problem": None, "relay_reply": "", "to": to}
    try:
        message.send()
    except Exception as error:
        report |= {"ok": False, "problem": explain(error), "relay_reply": reply(error)[-300:]}
    report["at"] = timezone.now().isoformat(timespec="seconds")
    defaults = {"value": json.dumps(report), "category": "SMTP"}
    InstanceConfiguration.objects.update_or_create(key=LAST_TEST, defaults=defaults)
    return _explained(report, locale)


def _last_test(locale):
    stored = secrets.get_value(LAST_TEST)
    return _explained(json.loads(stored), locale) if stored else None


def _explained(report, locale):
    problem = report.pop("problem")
    return {**report, "explanation": i18n.t(f"mail.{problem}", locale) if problem else None}


def failures():
    """Emails that were not delivered. Whoever sends a test or writes to the support sees at once how that went, and
    there is nothing left to send again."""
    failed = Email.objects.filter(state=Email.State.FAILED)
    return failed.exclude(kind__in=(TEST, "support.message")).order_by("-created_at")


def next_attempts(emails):
    """Email ID -> when it is tried again by itself."""
    waiting = Job.objects.filter(state=Job.State.QUEUED, payload__email__in=[str(email.id) for email in emails])
    return dict(waiting.values_list("payload__email", "run_at"))


def retry(emails):
    """Try these again now. Refuses when no email can be sent with the settings as they are. Answers how many."""
    mail.relay().check_settings()
    count = 0
    for email in emails:
        job = Job.objects.filter(payload__email=str(email.id)).order_by("-created_at").first()
        if job is None:
            continue
        if Job.objects.filter(id=job.id, state=Job.State.QUEUED).update(run_at=timezone.now()) or jobs.retry(job.id):
            # Out of the list. It comes back if it fails again.
            Email.objects.filter(id=email.id, state=Email.State.FAILED).update(state=Email.State.QUEUED)
            count += 1
    return count
