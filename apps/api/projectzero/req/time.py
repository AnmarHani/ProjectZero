# SPDX-License-Identifier: AGPL-3.0-only

"""The requests that a person may log time on: those they resolve. Whoever sent a request never sees its time."""

from projectzero.core import hooks
from projectzero.core.permissions import DEPT_REQUESTS_RESOLVE
from projectzero.org import access
from projectzero.req.models import Request


def to_log_time_on(user_id):
    types = access.types_with(user_id, DEPT_REQUESTS_RESOLVE)
    found = Request.objects.visible_to(user_id, include_emergency=False).filter(type__in=types)
    return found.exclude(opened_at=None).exclude(requester=user_id).values("issue")


hooks.register("requests_to_log_time_on", to_log_time_on)
