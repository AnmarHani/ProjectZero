# SPDX-License-Identifier: AGPL-3.0-only

"""Who has a request, in Plane's own row for that. Plane's serializer would drop them, because it looks for a member of
the project, and a queue has none."""

from itertools import zip_longest

from django.db.models import Exists, OuterRef

from projectzero.req.content import issue
from plane.db.models import IssueAssignee


def all_of(request):
    """In the order they joined. Queue projects have no project members."""
    rows = IssueAssignee.objects.filter(issue=request.pk).select_related("assignee").order_by("created_at", "id")
    return [row.assignee for row in rows]


def of(request):
    """The first person, or None."""
    return next(iter(all_of(request)), None)


def taken(**by):
    """For a query of requests: those that somebody has. `taken(assignee=user_id)`: those that this person has."""
    return Exists(IssueAssignee.objects.filter(issue=OuterRef("issue"), **by))


def set(request, person, actor):
    """Give it to the person, or to nobody (None)."""
    replace(request, [person] if person else [], actor)


def replace(request, people, actor):
    """Preserve the original assignment and its age when a colleague joins or leaves."""
    current = all_of(request)
    removed = [user for user in current if user not in people]
    added = [user for user in people if user not in current]
    if not removed and not added:
        return
    if removed:
        IssueAssignee.objects.filter(issue=request.pk, assignee__in=removed).delete()
    for person in added:
        IssueAssignee(issue=request.issue, project=request.issue.project, assignee=person).save()
    request.issue.save(update_fields=["updated_at", "updated_by"])
    for old, new in zip_longest(removed, added):
        issue.log(request, actor, "assignees", old and old.id, new and new.id)
