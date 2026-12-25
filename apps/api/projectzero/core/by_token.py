# SPDX-License-Identifier: AGPL-3.0-only

"""Whether what runs now answers a program with an access token, or somebody who is signed in.

`projectzero.org.tokens` accepts tokens and opens `use` around the answer. The access layer asks `places_of` what the
token leaves out, whoever mixes areas in one answer asks `allows`, and the log asks `via`.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import NamedTuple
from uuid import UUID

READ, WRITE = "read", "write"
# How the person of a request proved who they are, in `request.pz_signed_in_by`. The gate refuses a person without it.
SESSION, TOKEN = "session", "token"


class Used(NamedTuple):
    id: UUID
    name: str
    user_id: UUID
    # {area: READ or WRITE}
    areas: dict
    # The places the token was limited to, each as {"project": ID} or {"department": ID}. None for no limit.
    places: tuple | None


_used = ContextVar("token_in_use", default=None)
_started_by = ContextVar("job_started_by_token", default=None)


@contextmanager
def _set(*pairs):
    tokens = [(variable, variable.set(value)) for variable, value in pairs]
    try:
        yield
    finally:
        for variable, token in reversed(tokens):
            variable.reset(token)


def use(used):
    return _set((_used, used))


def job(via):
    """A job works with all rights of its person, also when it runs in the process that answers the token."""
    return _set((_used, None), (_started_by, via))


def whole():
    """For what is worked out about the same person and does not go into the answer, such as who gets a notice."""
    return _set((_used, None), (_started_by, via()))


def current():
    return _used.get()


def came_with_one(request):
    return getattr(getattr(request, "_request", request), "pz_signed_in_by", None) == TOKEN


def allows(area, level=READ):
    """Whether the answer may hold something of this area. Always, for somebody who is signed in."""
    used = _used.get()
    return used is None or used.areas.get(area) in ((READ, WRITE) if level == READ else (WRITE,))


def is_of(user_id):
    """Whether the answer goes to a token of this person."""
    used = _used.get()
    return used is not None and str(used.user_id) == str(user_id)


def places_of(user_id):
    """The places that the token leaves of what this person has, or None for all of them."""
    return _used.get().places if is_of(user_id) else None


def link_seconds(usual):
    """How long a link to a file works. It opens the file without the token, so it must not outlast it by much."""
    return usual if _used.get() is None else min(usual, 300)


def via():
    """What the log and the jobs that follow keep of the token, or None."""
    used = _used.get()
    if used is None:
        return _started_by.get()
    return {"id": str(used.id), "name": used.name, "user": str(used.user_id)}
