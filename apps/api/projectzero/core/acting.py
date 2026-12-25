# SPDX-License-Identifier: AGPL-3.0-only

"""Whose name stands on what is written now. An automation has the rights of its owner and shows another name."""

from contextlib import contextmanager
from contextvars import ContextVar

_shown = ContextVar("shown_as", default=None)


@contextmanager
def shown_as(user):
    token = _shown.set(user)
    try:
        yield
    finally:
        _shown.reset(token)


def shown(user):
    """`user` is who does it. The rights are always theirs, and so is the line in the audit log."""
    return _shown.get() or user
