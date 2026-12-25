# SPDX-License-Identifier: AGPL-3.0-only

"""A message to the support address of the organization. It is sent while the person waits, so that they know whether it
left, and nothing of it stays here."""

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from projectzero.core import branding, i18n, mail
from projectzero.core.errors import Conflict, Invalid
from projectzero.core.mail_models import Email
from plane.license.utils.instance_value import get_email_configuration
from plane.utils.email import generate_plain_text_from_html

KIND = "support.message"
SECONDS = 20
# The proxy takes 5 MB for the whole message.
MOST_BYTES = 4 * branding.MB


def address():
    """The email address for questions, or None without one. An organization can name a web page instead."""
    target = branding.current().support_target
    return target if target and not target.startswith("https://") else None


def send(person, text, page, picture=None):
    """`page` is the address where the person was, and `picture` an uploaded file. Raises when it was not sent."""
    to = address()
    if to is None:
        raise Conflict("no_support_address", message_key="support.no_address")
    image = _image(picture) if picture else None
    locale = i18n.locale_of(None)
    context = {
        "name": person.display_name,
        "writer": person.email,
        "text": text,
        "url": page,
        "has_picture": bool(image),
        "email": to,
        "locale": locale,
    }
    html = render_to_string("emails/support_message.html", context)
    message = EmailMultiAlternatives(
        "",
        generate_plain_text_from_html(html),
        get_email_configuration()[-1],
        [to],
        reply_to=[person.email],
        connection=mail.relay(SECONDS),
    )
    message.attach_alternative(html, "text/html")
    if image:
        message.attach(f"picture.{branding.EXTENSIONS[image.type]}", image.data, image.type)
    message.pz_email = Email.objects.create(recipient=to, kind=KIND, locale=locale)
    try:
        message.send()
    except Exception as error:
        raise Conflict("support_not_sent", message_key="support.not_sent") from error


def _image(upload):
    if upload.size > MOST_BYTES:
        raise Invalid("picture_too_large", message_key="support.picture_too_large")
    data = upload.read()
    if (type := branding.photo_type(data)) is None:
        raise Invalid("picture_wrong_type", message_key="support.picture_wrong_type")
    return branding.Image(data, type)
