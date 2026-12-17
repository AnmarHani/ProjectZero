# SPDX-License-Identifier: AGPL-3.0-only

"""Who has a request, in Plane's own row for that. Plane's serializer would drop them, because it looks for a member of
the project, and a queue has none."""

from django.db.models import Exists, OuterRef

from orgdesk.req.content import issue
from plane.db.models import IssueAssignee


def of(request):
    """The person, or None."""
    row = IssueAssignee.objects.filter(issue=request.pk).select_related("assignee").first()
    return row and row.assignee


def taken(**by):
    """For a query of requests: those that somebody has. `taken(assignee=user_id)`: those that this person has."""
    return Exists(IssueAssignee.objects.filter(issue=OuterRef("issue"), **by))


def set(request, person, actor):
    """Give it to the person, or to nobody (None)."""
    before = of(request)
    if person == before:
        return
    IssueAssignee.objects.filter(issue=request.pk).delete()
    if person:
        IssueAssignee(issue=request.issue, project=request.issue.project, assignee=person).save()
    request.issue.save(update_fields=["updated_at", "updated_by"])
    issue.log(request, actor, "assignees", before and before.id, person and person.id)
