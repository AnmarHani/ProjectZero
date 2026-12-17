# SPDX-License-Identifier: AGPL-3.0-only

from contextlib import contextmanager
from contextvars import ContextVar
from functools import partial

from django.db import transaction

_waiting = ContextVar("tasks_wait_for_commit", default=False)


@contextmanager
def tasks_after_commit():
    """Tasks that Plane starts inside are sent when the transaction is committed, and not at all if it is undone.

    Plane's views expect each change to be saved at once. In a transaction, a worker could run the task before the
    change can be seen, or clean up after a deletion that is then undone.
    """
    token = _waiting.set(True)
    try:
        yield
    finally:
        _waiting.reset(token)


def install(app):
    send = app.Task.apply_async

    def apply_async(task, *args, **kwargs):
        if not _waiting.get():
            return send(task, *args, **kwargs)
        # The change is saved by then, so a task that cannot be sent must not turn the answer into an error.
        transaction.on_commit(partial(send, task, *args, **kwargs), robust=True)

    app.Task.apply_async = apply_async
