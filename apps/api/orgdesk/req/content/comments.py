# SPDX-License-Identifier: AGPL-3.0-only

"""Comments on a request, in Plane's own rows. `access` is written each time, because Plane's default is a private one:
whoever forgets to choose would hide an answer from its reader."""

from html import unescape

import nh3
from django.utils.html import strip_tags

from orgdesk.core.errors import Invalid
from plane.db.models import IssueComment
from plane.utils.content_validator import (
    ALLOWED_STYLE_PROPERTIES,
    ALLOWED_TAGS,
    ATTRIBUTES,
    SAFE_PROTOCOLS,
    validate_html_content,
)

PUBLIC, PRIVATE = "EXTERNAL", "INTERNAL"

# Files and mentions come later (TK-199), each with its own question of who may open what.
NOT_YET = {"img", "image-component", "mention-component"}


def of(request, with_private):
    """The oldest first."""
    rows = IssueComment.objects.filter(issue=request.pk).order_by("created_at", "id")
    return rows if with_private else rows.filter(access=PUBLIC)


def add(request, actor, html, private):
    comment = IssueComment(
        issue=request.issue,
        project=request.issue.project,
        actor=actor,
        comment_html=_clean(html),
        access=PRIVATE if private else PUBLIC,
    )
    comment.save()
    return comment


def _clean(html):
    """As Plane cleans a comment, and then without what is not here yet. The text of it stays."""
    is_valid, _, clean = validate_html_content(html)
    if not is_valid:
        raise Invalid("unreadable", message_key="request_comments.unreadable")
    clean = nh3.clean(
        clean or "",
        tags=ALLOWED_TAGS - NOT_YET,
        attributes=ATTRIBUTES,
        url_schemes=SAFE_PROTOCOLS,
        filter_style_properties=ALLOWED_STYLE_PROPERTIES,
    )
    if not unescape(strip_tags(clean)).strip():
        raise Invalid("empty", message_key="request_comments.empty")
    return clean
