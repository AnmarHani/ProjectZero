# SPDX-License-Identifier: AGPL-3.0-only

"""Comments on a request. Whoever may open it reads the public ones. Private notes are for those who do the work and
are kept from the other side: its requester and everyone who has been asked to approve it (FR-13.6)."""

from orgdesk.core.errors import Conflict, Refused
from orgdesk.req import events, visibility
from orgdesk.req.content import comments
from orgdesk.req.models import Assignment, Status
from orgdesk.req.service import lifecycle
from orgdesk.req.service.base import locked
from orgdesk.req.service.drafts import is_theirs

Standard = Status.Standard


def may_see_private(user_id, request, lines):
    """`lines` is the answer of `visibility.lines`. Whoever is on the other side sees no note, whatever else they are.
    An approver is on it from the start and for good: also before their step, after it and in an earlier round."""
    if not lines & {"resolver", "manager"} or is_theirs(request, user_id):
        return False
    return not Assignment.objects.of(request).filter(approver=user_id).exists()


def may_comment(request, lines):
    """Not on a draft, which nobody else reads. Emergency access is for reading."""
    return request.submitted_at is not None and bool(lines - {"emergency"})


def list(user_id, request):
    """Those that the person may read, the oldest first."""
    return comments.of(request, may_see_private(user_id, request, visibility.lines(user_id, request)))


def add(user, request_id, body, private):
    """`body` is HTML from Plane's editor."""
    with locked(request_id, user.id) as request:
        lines = visibility.lines(user.id, request)
        if request.submitted_at is None:
            raise Conflict("not_sent", message_key="request_comments.not_sent")
        if not may_comment(request, lines):
            raise Refused()
        if private and not may_see_private(user.id, request, lines):
            raise Refused("no_private_notes", message_key="request_comments.no_private_notes")
        comment = comments.add(request, user, body, private)
        events.emit("commented", request, user, comment_id=comment.id, private=private)
        if request.status.standard == Standard.WAITING_FOR_REQUESTER and is_theirs(request, user.id):
            # This is the answer it waited for. The system moves it, because its requester has no right to.
            lifecycle.move(request, Standard.IN_PROGRESS)
    return comment
