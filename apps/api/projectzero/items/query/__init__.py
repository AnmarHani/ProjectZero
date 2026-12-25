# SPDX-License-Identifier: AGPL-3.0-only

"""One filter engine for every list of work items: Plane's lists, saved views, dashboard cards and automation, so that
a condition means the same everywhere.

    queryset, ignored = query.apply(Issue.issue_objects.filter(project__in=readable), tree, user.id)

The queryset holds only what the person may open: a filter narrows it and never widens it. `ignored` names the
conditions on custom fields that were dropped because the person may not use the field, or it is gone.
"""

from types import SimpleNamespace

from rest_framework.exceptions import ValidationError

from projectzero.core.errors import Invalid
from projectzero.items.query.backend import PzFilterBackend
from projectzero.items.query.conditions import LOOKUPS
from plane.db.models import Issue
from plane.utils.filters import IssueFilterSet

__all__ = ["LOOKUPS", "apply", "check", "matches"]

# What one of Plane's lists tells the backend about itself.
_LIST = SimpleNamespace(filterset_class=IssueFilterSet)


def apply(queryset, tree, user_id, project_id=None):
    """`(queryset, ignored)` for a queryset of Plane's `Issue`. With `project_id` the person may filter by the fields of
    that project, otherwise by those of every place they may read.

    Raises `422 invalid_filter` with the `path` and the `code` of the condition for a tree that cannot run.
    """
    backend = PzFilterBackend(user_id, project_id)
    try:
        return backend.filter_queryset(None, queryset, _LIST, filter_data=tree or {}), backend.ignored
    except ValidationError as error:
        details = {"path": str(error.detail.get("path", "")), "code": str(error.detail["code"])}
        raise Invalid("invalid_filter", details) from None


def matches(issue_id, tree, user_id):
    """Whether the item meets the conditions, as the person reads them."""
    return apply(Issue.objects.filter(pk=issue_id), tree, user_id)[0].exists()


def check(tree, user_id, project_id=None):
    """The keys that would be ignored, or `422 invalid_filter` as in `apply`. Nothing is counted."""
    return apply(Issue.objects.none(), tree, user_id, project_id)[1]
