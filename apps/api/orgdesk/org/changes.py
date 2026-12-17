# SPDX-License-Identifier: AGPL-3.0-only

"""The one way to change people, groups, departments, audiences, roles and grants.

    with changes.change(request.user, reason) as ch:
        people.set_manager(ch, person, manager)

The change, its log entries and everything that follows from it are saved together or not at all. The models of
`orgdesk.org` refuse to be written anywhere else.
"""

from contextlib import contextmanager
from contextvars import ContextVar

from django.db import connection, transaction

from orgdesk.core import audit

# Any number that nothing else in this database locks.
LOCK = 0x0D0126

_open = ContextVar("open_change", default=None)
_before_commit = []


class Change:
    def __init__(self, actor, reason=None):
        self.actor = actor
        self.reason = (reason or "").strip()
        # IDs of everyone whose access or place in the organization may be different afterwards.
        self.affected_users = set()

    def audit(self, action, **entry):
        return audit.record(action, actor=self.actor, reason=self.reason, **entry)


def before_commit(fn):
    """Call `fn(ch)` at the end of every change. What it writes belongs to the change; an error undoes all of it."""
    _before_commit.append(fn)
    return fn


@contextmanager
def change(actor, reason=None):
    """Changes wait for each other, so two of them cannot each be right alone and wrong together: two managers who
    remove each other, or two people who become each other's manager."""
    if _open.get():
        raise RuntimeError("A change is already open: pass it on instead of opening another one")
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [LOCK])
        ch = Change(actor, reason)
        token = _open.set(ch)
        try:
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
