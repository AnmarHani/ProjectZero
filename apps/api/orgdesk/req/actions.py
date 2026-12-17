# SPDX-License-Identifier: AGPL-3.0-only

"""What the person who reads a request may do with it. This only says which buttons to show: each command decides for
itself."""

from orgdesk.req import visibility
from orgdesk.req.service.drafts import is_editable
from orgdesk.req.service.submit import can_cancel

_providers = []


def provider(fn):
    """`fn(request, user_id, lines)` returns a set of keys. `lines` is the answer of `visibility.lines`."""
    _providers.append(fn)
    return fn


def of(request, user_id):
    lines = visibility.lines(user_id, request)
    return sorted(set().union(*(fn(request, user_id, lines) for fn in _providers)))


@provider
def _of_its_requester(request, user_id, lines):
    found = {"edit", "submit"} if is_editable(request, user_id) else set()
    return found | ({"cancel"} if can_cancel(request, user_id) else set())
