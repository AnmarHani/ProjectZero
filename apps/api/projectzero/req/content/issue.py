# SPDX-License-Identifier: AGPL-3.0-only

"""The only place that writes Plane's rows for a request. Plane sends no notice or email from here: that is done by its
views and tasks, which a request never passes through."""

from django.db.models import Q
from django.utils import timezone

from projectzero.core import acting
from projectzero.req.content import comments
from plane.db.models import Issue, IssueActivity

# The field of a line that says which answer is different. The line names the question and nothing that was answered.
ANSWER = "answer"


def of(requests_qs):
    """The work items of `requests_qs`, a queryset that already came through `visible_to`."""
    return Issue.objects.filter(pk__in=requests_qs.order_by().values("pk"))


def create(queue, item_type, title, actor):
    """A work item in the queue of a department, in the state of a draft. Plane gives it the next number."""
    item = Issue(project=queue, type=item_type.issue_type, name=title)
    item.save(created_by_id=acting.shown(actor).id)
    return item


def set_title(request, title):
    request.issue.name = title
    request.issue.save(update_fields=["name", "updated_at", "updated_by"])


def set_state(request):
    """Plane's state for the status of the request."""
    request.issue.state = request.status.state
    request.issue.save(update_fields=["state", "updated_at", "updated_by"])


def set_priority(request, priority, actor):
    """One of Plane's five."""
    before, request.issue.priority = request.issue.priority, priority
    request.issue.save(update_fields=["priority", "updated_at", "updated_by"])
    log(request, actor, "priority", before, priority)


def history(request):
    """The lines that `log` wrote, the oldest first."""
    return IssueActivity.objects.filter(issue=request.pk).select_related("actor").order_by("created_at", "id")


def delete(request):
    """For good, with the request itself and everything else that hangs on it. The history would be left behind."""
    IssueActivity.all_objects.filter(Q(issue=request.pk) | Q(issue_comment__issue=request.pk)).delete()
    comments.delete(comments.all_of(request))
    Issue.all_objects.filter(pk=request.pk).delete()


def log(request, actor, field, old, new, new_id=None, comment=""):
    """A line in the history of the item. `old` and `new` are keys such as `open` or IDs, never a text that a person
    wrote. That goes into `comment`, as the reason for sharing a request does."""
    IssueActivity(
        issue=request.issue,
        project=request.issue.project,
        actor=acting.shown(actor),
        verb="updated",
        field=field,
        old_value=old,
        new_value=new,
        new_identifier=new_id,
        comment=comment,
        epoch=int(timezone.now().timestamp()),
    ).save()
