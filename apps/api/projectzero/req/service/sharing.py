# SPDX-License-Identifier: AGPL-3.0-only

"""One request is opened to the org admins, with a reason, and closed to them again: by its requester, or by a manager
of such requests."""

from django.utils import timezone

from projectzero.core import audit
from projectzero.core.errors import Invalid, Refused
from projectzero.core.permissions import DEPT_REQUESTS_SHARE, TYPE
from projectzero.org import access
from projectzero.req import events
from projectzero.req.content import issue
from projectzero.req.service.base import locked
from projectzero.req.service.drafts import is_theirs
from projectzero.req.service.submit import record

audit.register_action("request.shared", "request", keys=("type", "version", "requester_id"), reason_required=True)
audit.register_action("request.unshared", "request", keys=("type", "version", "requester_id"))


def share(user, request_id, reason=""):
    return _change(user, request_id, True, reason.strip())


def unshare(user, request_id):
    return _change(user, request_id, False)


def may_share(request, user_id):
    """Not a draft, which nobody else reads."""
    return request.submitted_at is not None and (
        is_theirs(request, user_id) or access.can(user_id, DEPT_REQUESTS_SHARE, {TYPE: request.type_id})
    )


def _change(user, request_id, wanted, reason=""):
    with locked(request_id, user.id) as request:
        if not may_share(request, user.id):
            raise Refused()
        if wanted == (request.shared_with_admins_at is not None):  # They pressed twice.
            return request
        if wanted and not reason:
            raise Invalid("reason_required", message_key="requests.share_reason")
        request.shared_with_admins_at = timezone.now() if wanted else None
        request.shared_by = user if wanted else None
        request.save(update_fields=["shared_with_admins_at", "shared_by", "updated_at"])
        name = "shared" if wanted else "unshared"
        issue.log(request, user, "shared", None, name, comment=reason)
        record(f"request.{name}", request, user, reason)
        events.emit(name, request, user)
    return request
