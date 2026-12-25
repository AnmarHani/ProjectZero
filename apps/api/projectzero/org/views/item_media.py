# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


"""Files of the one item being read. The URLs convey no access on their own."""

from html.parser import HTMLParser
from urllib.parse import urlsplit
from uuid import UUID

from django.contrib.auth.models import AnonymousUser
from django.db.models import Q
from django.http import FileResponse

from projectzero.core import hooks
from projectzero.core.errors import NotFound
from projectzero.org.access import read
from plane.db.models import FileAsset, IssueComment
from plane.settings.storage import S3Storage


class _Sources(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = set()
        self.feed(html or "")

    def handle_starttag(self, tag, attrs):
        if tag not in {"img", "image-component"}:
            return
        src = dict(attrs).get("src") or ""
        try:
            self.ids.add(UUID(urlsplit(src).path.rstrip("/").rsplit("/", 1)[-1]))
        except ValueError:
            pass


def _assets(issue):
    return FileAsset.objects.filter(
        Q(project=issue.project) | Q(project=None),
        workspace_id=issue.workspace_id,
        is_uploaded=True,
        is_deleted=False,
        is_archived=False,
        page=None,
        draft_issue=None,
    )


def _attachments(issue, user):
    rows = _assets(issue).filter(issue=issue, comment=None, entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT)
    return hooks.call("visible_files", rows, user, default=rows)


def files(request, issue, lent):
    """Ordinary project members keep their download links. A borrowed item always checks the grant at download."""
    found = _attachments(issue, AnonymousUser() if lent else request.user)
    if not found:
        return []
    storage = None if lent else S3Storage(request=request)
    return [
        {
            "id": file.id,
            "issue_id": issue.id,
            "attributes": file.attributes,
            "asset_url": f"{request.path}?attachment={file.id}"
            if lent
            else storage.generate_presigned_url(
                file.asset.name, disposition="attachment", filename=file.attributes.get("name")
            ),
            "created_by": file.created_by_id,
            "created_at": file.created_at,
            "updated_by": file.updated_by_id,
            "updated_at": file.updated_at,
        }
        for file in found
    ]


def _picture(issue, pk):
    # A deleted comment or an old description cannot keep its pictures available.
    rows = _assets(issue).filter(pk=pk)
    kinds = FileAsset.EntityTypeContext
    row = rows.filter(issue=issue, comment=None, entity_type=kinds.ISSUE_DESCRIPTION).first()
    if row:
        return row if pk in _Sources(issue.description_html).ids else None
    row = (
        rows.filter(
            Q(issue=None) | Q(issue=issue),
            comment__in=IssueComment.objects.filter(issue=issue, project=issue.project),
            entity_type=kinds.COMMENT_DESCRIPTION,
        )
        .select_related("comment")
        .first()
    )
    return row if row and pk in _Sources(row.comment.comment_html).ids else None


def _image_type(data):
    # The uploader also supplied the filename and declared type. Never render an active document inline.
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return None


def media(request, issue):
    if not read.emergency_access(request.user.id).filter(issue=issue).exists():
        raise NotFound()
    picture = "picture" in request.query_params
    try:
        pk = UUID(request.query_params["picture" if picture else "attachment"])
    except ValueError:
        raise NotFound() from None
    row = _picture(issue, pk) if picture else _attachments(issue, AnonymousUser()).filter(pk=pk).first()
    if not row or not row.asset:
        raise NotFound()
    try:
        file = row.asset.open("rb")
        signature = file.read(16)
        file.seek(0)
    except OSError:
        raise NotFound() from None
    mime = _image_type(signature)
    if picture and not mime:
        file.close()
        raise NotFound()
    if not mime:
        mime = "application/pdf" if signature.startswith(b"%PDF-") else "application/octet-stream"
    response = FileResponse(
        file, as_attachment=not picture, filename=row.attributes.get("name") or str(pk), content_type=mime
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "private, no-store"
    return response
