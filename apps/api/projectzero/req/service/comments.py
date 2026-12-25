# SPDX-License-Identifier: AGPL-3.0-only

"""Comments on a request. Whoever may open it reads the public ones. Private notes are for those who do the work and
are kept from the other side: its requester and everyone who has been asked to approve it."""

from contextlib import contextmanager
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.req import audience, events, visibility
from projectzero.req.content import comments, files
from projectzero.req.models import Assignment, Status
from projectzero.req.service import lifecycle, targets
from projectzero.req.service.base import locked
from projectzero.req.service.drafts import is_theirs

Standard = Status.Standard

# Whoever wrote something may put it right for this long.
CHANGEABLE = timedelta(minutes=15)


def may_see_private(user_id, request, lines):
    """`lines` is the answer of `visibility.lines`. Whoever is on the other side sees no note, whatever else they are.
    An approver is on it from the start and for good: also before their step, after it and in an earlier round. So is
    whoever stands in for one."""
    if not lines & {"resolver", "manager"} or is_theirs(request, user_id):
        return False
    return not Assignment.objects.of(request).filter(Q(approver=user_id) | Q(stand_in=user_id)).exists()


def may_comment(request, lines):
    """Not on a draft, which nobody else reads. Emergency access is for reading."""
    return request.submitted_at is not None and bool(lines - {"emergency"})


def is_fresh(row):
    """A comment or a file that whoever wrote it may still change."""
    return timezone.now() < row.created_at + CHANGEABLE


def list(user_id, request):
    """Those that the person may read, the oldest first."""
    return comments.of(request, may_see_private(user_id, request, visibility.lines(user_id, request)))


def check_writer(user_id, request, private):
    lines = visibility.lines(user_id, request)
    if request.submitted_at is None:
        raise Conflict("not_sent", message_key="request_comments.not_sent")
    if not may_comment(request, lines):
        raise Refused()
    if private and not may_see_private(user_id, request, lines):
        raise Refused("no_private_notes", message_key="request_comments.no_private_notes")
    return lines


def add(user, request_id, body, private, file_ids=()):
    """`body` is HTML from Plane's editor. `file_ids` were sent before, see `files.begin`."""
    with locked(request_id, user.id) as request:
        lines = check_writer(user.id, request, private)
        body = comments.clean(body, audience.of(request, private=private), with_files=bool(file_ids))
        comment = comments.add(request, user, body, private)
        _attach(request, user, comment, file_ids)
        if not private and "resolver" in lines and not is_theirs(request, user.id):
            targets.replied(request, comment.created_at)
        named = comments.mentioned(comment.comment_html)
        events.emit("commented", request, user, comment_id=comment.id, private=private, mentioned=named)
        if request.status.standard == Standard.WAITING_FOR_REQUESTER and is_theirs(request, user.id):
            # This is the answer it waited for. The system moves it, because its requester has no right to.
            lifecycle.move(request, Standard.IN_PROGRESS)
    return comment


def edit(user, request_id, comment_id, body, file_ids=()):
    """`file_ids` are all that it has from now on."""
    with _own(user, request_id, comment_id) as (request, comment):
        private, before = comment.access == comments.PRIVATE, comments.mentioned(comment.comment_html)
        body = comments.clean(body, audience.of(request, private=private), with_files=bool(file_ids))
        comments.rewrite(comment, body)
        kept = files.of(request).filter(files.in_comments([comment]))
        files.delete(kept.exclude(id__in=file_ids))
        held = {id for id in kept.values_list("id", flat=True)}
        _attach(request, user, comment, set(file_ids) - held)
        if new := comments.mentioned(comment.comment_html) - before:
            events.emit("mentioned", request, user, private=private, mentioned=new)
    return comment


def delete(user, request_id, comment_id):
    with _own(user, request_id, comment_id) as (request, comment):
        files.delete(files.of(request).filter(files.in_comments([comment])))
        comments.delete(comments.all_of(request).filter(pk=comment.pk))


@contextmanager
def _own(user, request_id, comment_id):
    """One's own comment, while it may still be changed. One that the person cannot read is not there for them."""
    with locked(request_id, user.id) as request:
        comment = list(user.id, request).filter(pk=comment_id).first()
        if comment is None:
            raise NotFound()
        if comment.actor_id != user.id:
            raise Refused()
        if not is_fresh(comment):
            raise Conflict("too_late", message_key="request_comments.too_late")
        yield request, comment


def _attach(request, user, comment, file_ids):
    """Files that the person has sent for a comment and not used yet."""
    if not file_ids:
        return
    waiting = files.waiting(request, user.id)
    rows = files.of(request).filter(
        waiting, id__in=file_ids, entity_type=files.IN_COMMENT, storage_metadata__has_key="ContentLength"
    )
    if rows.count() != len(set(file_ids)):
        raise Invalid("unknown_file", message_key="request_files.not_arrived")
    files.put_in(comment, files.of(request).filter(id__in=file_ids))
