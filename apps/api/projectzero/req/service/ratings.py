# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The request lock serializes first ratings, edits, closure and reopening."""

from datetime import timedelta

from django.utils import timezone

from projectzero.core.errors import Conflict, Refused
from projectzero.req.models import Status
from projectzero.req.rating_models import Rating
from projectzero.req.service.base import locked
from projectzero.req.service.drafts import is_theirs
from projectzero.req.service.lifecycle import manages

EDIT_WINDOW = timedelta(days=7)
FINISHED = (Status.Standard.RESOLVED, Status.Standard.CLOSED)


def _open(request, current, now):
    if request.status.standard not in FINISHED:
        return False
    if current:
        return now < current.editable_until
    if request.status.standard == Status.Standard.CLOSED:
        return bool(request.closed_at and now < request.closed_at + EDIT_WINDOW)
    return True


def for_detail(request, user_id):
    """Respondents may change their answer for one week. Only managers can also read it."""
    own = is_theirs(request, user_id)
    if not (own or manages(request, user_id)):
        return None, False
    current = Rating.objects.visible_to(user_id).filter(pk=request.pk).first()
    data = None
    if current:
        data = {
            "score": current.score,
            "comment": current.comment,
            "rated_at": current.rated_at,
            "editable_until": current.editable_until,
        }
    # A reopen clears resolved_at. Keep the original response visible and read-only.
    return data, own and request.resolved_at is not None and _open(request, current, timezone.now())


def rate(user, request_id, score, comment=""):
    with locked(request_id, user.id) as request:
        if not is_theirs(request, user.id):
            raise Refused()
        if request.status.standard not in FINISHED or not request.resolved_at:
            raise Conflict("not_resolved", message_key="lifecycle.rating_unavailable")
        now = timezone.now()
        current = Rating.objects.visible_to(user.id).filter(pk=request_id).first()
        if not _open(request, current, now):
            raise Conflict("rating_closed", message_key="lifecycle.rating_closed")
        first = current is None
        if first:
            current = Rating(request=request, rated_at=now, editable_until=now + EDIT_WINDOW)
        current.score, current.comment = score, comment
        current.save(force_insert=first)
        return request
