# SPDX-License-Identifier: AGPL-3.0-only

"""Emails of our own.

    mail.send("sara@example.com", "request.decided", "request_decided", {"code": "IT-142", ...})

The template is `projectzero/templates/emails/<template>.html`. Its heading is the subject, and the text version is made
from it. An email with a `dedupe_key` waits five minutes: lists in the context of a second one are added to the
first, and its other values replace the first one's.
"""

import uuid
from datetime import timedelta

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.mail.backend import EmailBackend
from projectzero.core.mail_models import Email
from plane.license.utils.instance_value import get_email_configuration
from plane.utils.email import generate_plain_text_from_html

MERGE_WINDOW = timedelta(minutes=5)

_builders = {}


def register_builder(kind, build):
    """`build(context)` runs at every attempt and gives the context to show, or None to send nothing.

    Use it for what must not be stored, like the secret of an invitation, and for what can change while the email
    waits, like the reader's access.
    """
    if kind in _builders:
        raise ValueError(f"Emails of kind {kind!r} already have a builder")
    _builders[kind] = build


def send(to, kind, template, context, *, locale=None, private=False, dedupe_key=None, reply_to=None):
    """Queue an email to one address. `reply_to` is a list of addresses. Without a `locale`, the language is that of the
    account with the address."""
    payload = {"email": str(uuid.uuid4()), "to": to, "kind": kind, "template": template, "context": context}
    payload |= {"locale": locale, "private": private, "reply_to": reply_to or []}
    run_at = timezone.now() + MERGE_WINDOW if dedupe_key else None
    return jobs.enqueue("core.email", payload, run_at=run_at, dedupe_key=dedupe_key, private=private)


def relay(timeout=None):
    """A connection with the saved relay settings."""
    host, user, password, port, tls, ssl, _ = get_email_configuration()
    return EmailBackend(host, int(port or 587), user, password, use_tls=tls == "1", use_ssl=ssl == "1", timeout=timeout)


def _merge(waiting, new):
    context = dict(waiting["context"])
    for name, value in new["context"].items():
        context[name] = context[name] + value if isinstance(value, list) and name in context else value
    return {**waiting, "context": context}


@jobs.handler("core.email", merge=_merge)
def _send_now(payload):
    # Asked first: a builder may make a new secret, which would close the link in the email that is already there.
    if Email.objects.filter(id=payload["email"], state=Email.State.SENT).exists():
        return
    context = payload["context"]
    if build := _builders.get(payload["kind"]):
        context = build(context)
        if context is None:
            return
    private = payload["private"]
    email, _ = Email.objects.get_or_create(
        id=payload["email"],
        defaults={
            "recipient": "" if private else payload["to"],
            "kind": payload["kind"],
            "locale": payload["locale"] or "",
            "private": private,
        },
    )
    html = render_to_string(
        f"emails/{payload['template']}.html", {**context, "email": payload["to"], "locale": payload["locale"]}
    )
    message = EmailMultiAlternatives(
        "",
        generate_plain_text_from_html(html),
        get_email_configuration()[-1],
        [payload["to"]],
        connection=relay(),
        reply_to=payload.get("reply_to"),
    )
    message.attach_alternative(html, "text/html")
    message.pz_email = email
    message.send()
