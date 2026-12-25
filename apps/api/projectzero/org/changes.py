# SPDX-License-Identifier: AGPL-3.0-only

"""The one way to change people, teams, departments, audiences, roles and grants.

    with changes.change(request.user, reason) as ch:
        people.set_manager(ch, person, manager)

The change, its log entries and everything that follows from it are saved together or not at all. The models of
`projectzero.org` refuse to be written anywhere else.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

from crum import get_current_request
from django.db import connection, transaction
from django.utils import timezone

from projectzero.core import audit

# Any number that nothing else in this database locks.
LOCK = 0x0D0126

_open = ContextVar("open_change", default=None)
_at_start = []
_before_commit = []


class Change:
    def __init__(self, actor, reason=None):
        self.actor = actor
        self.reason = (reason or "").strip()
        self.started_at = timezone.now()
        # IDs of everyone whose access or place in the organization may be different afterwards.
        self.affected_users = set()
        # What the functions of `at_start` saw, for those of `before_commit`.
        self.before = {}

    def audit(self, action, **entry):
        return audit.record(action, actor=self.actor, reason=self.reason, **entry)


def at_start(fn):
    """Call `fn(ch)` at the start of every change, when no other change is under way and nothing is written yet."""
    _at_start.append(fn)
    return fn


def before_commit(fn):
    """Call `fn(ch)` at the end of every change. What it writes belongs to the change; an error undoes all of it."""
    _before_commit.append(fn)
    return fn


def wait_for_others():
    """From here to the end of the transaction, no change but this one runs. What the request read before the wait may
    be different by now, so it is read again."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [LOCK])
    _forget()


@contextmanager
def change(actor, reason=None):
    """Changes wait for each other, so two of them cannot each be right alone and wrong together: two managers who
    remove each other, or two people who become each other's manager."""
    if _open.get():
        raise RuntimeError("A change is already open: pass it on instead of opening another one")
    with transaction.atomic():
        wait_for_others()
        ch = Change(actor, reason)
        token = _open.set(ch)
        try:
            for fn in _at_start:
                fn(ch)
            yield ch
            for fn in _before_commit:
                fn(ch)
        finally:
            _open.reset(token)


@contextmanager
def automatic():
    """For a row that follows from another one and that nobody decides on, such as the record of a new person."""
    token = _open.set(_open.get() or True)
    try:
        yield
    finally:
        _open.reset(token)


def is_open():
    return bool(_open.get())


def require():
    if not is_open():
        raise RuntimeError("Write this inside `changes.change(...)`")


def once_per_request(read):
    """Keep what `read(user_id)` says about a person until the request ends, and no longer.

    Inside a change it is read each time, and after a change it is read again.
    """

    @wraps(read)
    def kept(user_id):
        request = get_current_request()
        if request is None or is_open():
            return read(user_id)
        known = request.__dict__.setdefault("pz_kept", {})
        if (read, user_id) not in known:
            known[read, user_id] = read(user_id)
        return known[read, user_id]

    return kept


@before_commit
def _forget(ch=None):
    if request := get_current_request():
        request.__dict__.pop("pz_kept", None)
