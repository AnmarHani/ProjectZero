# SPDX-License-Identifier: AGPL-3.0-only

"""Scoped querysets for dashboard cards and drill-downs (FR-20.10, NFR-03, design 8.3).

Every row a card reads comes from a `Scoped` wrapper whose constructor requires a token private to this module, so
nothing outside `org.access` can feed an unscoped queryset into the card compiler.
"""

from orgdesk.org.access import read
from plane.db.models import Issue

__all__ = ["Scoped", "of", "register_source", "work_items"]

_TOKEN = object()
_sources = {}


class Scoped:
    """A queryset narrowed to what `viewer_id` may open from `source`. Only this module can build one."""

    __slots__ = ("_queryset", "_source", "_viewer_id")

    def __init__(self, queryset, viewer_id, source, *, _token=None):
        if _token is not _TOKEN:
            raise TypeError("Scoped querysets can only be built in orgdesk.org.access.scoped")
        self._queryset = queryset
        self._viewer_id = viewer_id
        self._source = source

    @property
    def queryset(self):
        return self._queryset

    @property
    def viewer_id(self):
        return self._viewer_id

    @property
    def source(self):
        return self._source


def register_source(name, fn):
    """Register `fn(user_id) -> QuerySet` for a card source whose visibility rule lives in an app below `org`."""
    _sources[name] = fn
    return fn


def work_items(user_id):
    """Plane's work items in projects the person can read, without drafts, deleted/archived items, queues or emergency
    access: a dashboard is not an emergency."""
    projects, _ = read.readable(user_id)
    rows = Issue.issue_objects.filter(project__in=projects)
    return Scoped(rows, user_id, "work_items", _token=_TOKEN)


def of(name, user_id):
    """The scoped queryset for a named card source."""
    if name == "work_items":
        return work_items(user_id)
    if name not in _sources:
        raise KeyError(name)
    return Scoped(_sources[name](user_id), user_id, name, _token=_TOKEN)
