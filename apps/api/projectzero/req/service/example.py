# SPDX-License-Identifier: AGPL-3.0-only

"""The one request of the example that the setup guide makes."""

from projectzero.req.models import Request
from projectzero.req.queues import number
from plane.db.models import Issue, IssueActivity


def number_for(user_id, request_id):
    """Its number, such as IT-4, or None for whoever may not open it."""
    request = Request.objects.visible_to(user_id).filter(pk=request_id).select_related("issue__project").first()
    return request and number(request.issue)


def remove(request_id):
    """For good, as nobody asked for it. Real requests are cancelled and stay."""
    for issue in Issue.all_objects.filter(id=request_id):
        # Its history does not go with it by itself, and the database refuses a history of nothing.
        IssueActivity.all_objects.filter(issue=issue).delete()
        issue.delete(soft=False)
