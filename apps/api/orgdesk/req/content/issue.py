# SPDX-License-Identifier: AGPL-3.0-only

"""The only place that writes Plane's rows for a request. Plane sends no notice or email from here: that is done by its
views and tasks, which a request never passes through."""

import time

from plane.db.models import Issue, IssueActivity


def of(requests_qs):
    """The work items of `requests_qs`, a queryset that already came through `visible_to`."""
    return Issue.objects.filter(pk__in=requests_qs.order_by().values("pk"))


def create(queue, item_type, title, actor):
    """A work item in the queue of a department, in the state of a draft. Plane gives it the next number."""
    item = Issue(project=queue, type=item_type.issue_type, name=title)
    item.save(created_by_id=actor.id)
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


def log(request, actor, field, old, new):
    """A line in the history of the item. `old` and `new` are keys such as `open` or IDs, never a text that a person
    wrote."""
    IssueActivity(
        issue=request.issue,
        project=request.issue.project,
        actor=actor,
        verb="updated",
        field=field,
        old_value=old,
        new_value=new,
        epoch=int(time.time()),
    ).save()
