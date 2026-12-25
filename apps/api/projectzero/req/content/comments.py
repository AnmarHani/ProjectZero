# SPDX-License-Identifier: AGPL-3.0-only

"""Comments on a request, in Plane's own rows. `access` is written each time, because Plane's default is a private one:
whoever forgets to choose would hide an answer from its reader."""

from html import unescape
from uuid import UUID

import nh3
from bs4 import BeautifulSoup
from django.utils import timezone
from django.utils.html import strip_tags

from projectzero.core import acting
from projectzero.core.errors import Invalid
from plane.db.models import Description, IssueComment
from plane.utils.content_validator import (
    ALLOWED_STYLE_PROPERTIES,
    ALLOWED_TAGS,
    ATTRIBUTES,
    SAFE_PROTOCOLS,
    validate_html_content,
)

PUBLIC, PRIVATE = "EXTERNAL", "INTERNAL"

# Files stand beside the text of a comment, see `files`.
LEFT_OUT = {"img", "image-component"}
MENTION = "mention-component"


def of(request, with_private):
    """The oldest first."""
    rows = IssueComment.objects.filter(issue=request.pk).order_by("created_at", "id")
    return rows if with_private else rows.filter(access=PUBLIC)


def all_of(request):
    """Also those that Plane has marked as deleted."""
    return IssueComment.all_objects.filter(issue=request.pk)


def add(request, actor, html, private):
    """`html` comes from `clean`."""
    comment = IssueComment(
        issue=request.issue,
        project=request.issue.project,
        actor=acting.shown(actor),
        comment_html=html,
        access=PRIVATE if private else PUBLIC,
    )
    comment.save()
    return comment


def rewrite(comment, html):
    comment.comment_html, comment.edited_at = html, timezone.now()
    comment.save()


def delete(rows):
    """For good. `rows` is part of `all_of`. Plane keeps a second copy of the text, which would stay behind."""
    copies = list(rows.values_list("description", flat=True))
    rows.delete()
    Description.all_objects.filter(pk__in=copies).delete()


def mentioned(html):
    """The IDs of the people it names."""
    return {id for tag in BeautifulSoup(html, "html.parser").find_all(MENTION) if (id := _person(tag))}


def clean(html, readers, *, with_files=False):
    """As Plane cleans a comment, and then without pictures and without a mention of anybody who is not in `readers`.
    The rest of the text stays. `with_files`: it may have no text of its own."""
    is_valid, _, clean = validate_html_content(html)
    if not is_valid:
        raise Invalid("unreadable", message_key="request_comments.unreadable")
    soup = BeautifulSoup(clean or "", "html.parser")
    for tag in soup.find_all(MENTION):
        if _person(tag) not in readers:
            tag.unwrap()
    clean = nh3.clean(
        str(soup),
        tags=ALLOWED_TAGS - LEFT_OUT,
        attributes=ATTRIBUTES,
        url_schemes=SAFE_PROTOCOLS,
        filter_style_properties=ALLOWED_STYLE_PROPERTIES,
    )
    if not (with_files or mentioned(clean) or unescape(strip_tags(clean)).strip()):
        raise Invalid("empty", message_key="request_comments.empty")
    return clean


def _person(tag):
    if tag.get("entity_name") != "user_mention":
        return None
    try:
        return UUID(tag.get("entity_identifier"))
    except (TypeError, ValueError):
        return None
