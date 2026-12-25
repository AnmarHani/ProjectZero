# SPDX-License-Identifier: AGPL-3.0-only

import logging
import re
from datetime import timedelta
from email import message_from_bytes
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.utils import formataddr, getaddresses, parseaddr
from html import unescape

from django.core.mail.backends.smtp import EmailBackend as DjangoBackend
from django.utils import timezone
from django.utils.html import strip_tags

from projectzero.core import branding, jobs
from projectzero.core.errors import Conflict
from projectzero.core.mail.explain import explain, reply
from projectzero.core.mail_models import Email
from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data, encrypt_data

logger = logging.getLogger("projectzero.mail")

TITLE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S)
RESEND = "core.email.resend"


class EmailBackend(DjangoBackend):
    """Every email passes here, Plane's included, and leaves a row in `Email`.

    Plane's tasks read the relay settings for each email and pass them to `get_connection`, so a change of the
    settings needs no restart.
    """

    def __init__(self, host=None, *args, timeout=None, **kwargs):
        self.has_host = bool(host)
        # Without a limit, a relay that does not answer would hold a worker for good.
        super().__init__(host, *args, timeout=timeout or 30, **kwargs)

    def send_messages(self, messages):
        sent = 0
        for message in messages or []:
            recipients = message.recipients()
            if not recipients:
                continue
            name = branding.current().product_name
            message.subject = _subject(message, name)
            message.from_email = formataddr((name, parseaddr(message.from_email)[1]))
            mime = message.message()
            _add_logo(mime)
            raw = mime.as_bytes(linesep="\r\n")

            email = getattr(message, "pz_email", None)
            if email is None:  # sent by Plane
                email = Email.objects.create(
                    recipient=", ".join(recipients), kind="plane", message=encrypt_data(raw.decode("utf-8"))
                )
            try:
                self.deliver(email, raw, recipients)
                sent += 1
            except Exception:
                if email.message:
                    jobs.enqueue(RESEND, {"email": str(email.id)}, run_at=timezone.now() + timedelta(minutes=1))
                if not self.fail_silently:
                    raise
        return sent

    def deliver(self, email, raw, recipients):
        """Send one finished message and record what became of it. Raises when the relay did not take it."""
        email.attempts += 1
        quiet, self.fail_silently = self.fail_silently, False
        opened = False
        try:
            self.check_settings()
            opened = self.open()
            sender = parseaddr(message_from_bytes(raw)["From"])[1]
            self.connection.sendmail(sender, recipients, raw)
        except Exception as error:
            email.state, email.last_error_plain = Email.State.FAILED, explain(error)
            # The reply often repeats the address, and sometimes a link it does not like.
            email.last_error_raw = "" if email.private else jobs.without_links(reply(error))[:500]
            raise
        else:
            email.state, email.sent_at = Email.State.SENT, timezone.now()
            email.message = email.last_error_plain = email.last_error_raw = ""
        finally:
            email.save()
            if opened:
                self.close()
            self.fail_silently = quiet

    def check_settings(self):
        if not self.has_host:
            raise Conflict("email_not_set_up", message_key="mail.email_not_set_up")
        if self.username and not self.password:
            stored = InstanceConfiguration.objects.filter(key="EMAIL_HOST_PASSWORD", is_encrypted=True).first()
            if stored and stored.value and not decrypt_data(stored.value):
                raise Conflict("email_password_unreadable", message_key="mail.email_password_unreadable")


def _subject(message, name):
    """Our templates say in their heading what the email is about, in the reader's language."""
    for content, mimetype in getattr(message, "alternatives", []):
        if mimetype == "text/html" and (title := TITLE.search(content)):
            return " ".join(unescape(strip_tags(title[1])).split())
    return re.sub(r"\bPlane\b", lambda _: name, " ".join(message.subject.split()))


def _add_logo(mime):
    """Put the logo into the email, beside the HTML that shows it. Loaded from our server, it would tell who reads the
    email and when, and many mail programs would not load it."""
    for parent in [part for part in mime.walk() if part.is_multipart()]:
        parts = parent.get_payload()
        for index, part in enumerate(parts):
            if part.get_content_type() == "text/html" and branding.LOGO_CID.encode() in part.get_payload(decode=True):
                try:
                    logo = branding.read_image(branding.mail_logo(branding.current()))
                    image = MIMEImage(logo.data, logo.type.removeprefix("image/"))
                except Exception:
                    # The email matters more. It shows the name instead.
                    logger.exception("The logo cannot be read, so an email is sent without it")
                    return
                image["Content-ID"] = f"<{branding.LOGO_CID}>"
                image["Content-Disposition"] = "inline"
                parts[index] = MIMEMultipart("related", _subparts=[part, image])


@jobs.handler(RESEND)
def resend(payload):
    from projectzero.core.mail import relay

    email = Email.objects.get(id=payload["email"])
    if email.message:
        recipients = [address for _, address in getaddresses([email.recipient])]
        relay().deliver(email, decrypt_data(email.message).encode("utf-8"), recipients)
