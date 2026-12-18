# SPDX-License-Identifier: AGPL-3.0-only

"""Making a work item the way Plane's own window makes one, for code that makes them without that window: templates,
and later personal tasks and meetings (design 11.14, "Creating one, and creating many").

    with crum.impersonate(person):
        item = create_item(project, {"name": "Order a laptop", "parent_id": str(parent.id)})
    after_create([(item, written)], project.workspace.slug, notify=False)

`create_item` runs in the caller's transaction and makes the work item with its assignees and labels, through Plane's
`IssueCreateSerializer`, with the context its view gives it. `after_create` starts, once the transaction is committed,
what Plane's view starts after a save: the history line, the first version of the description and the webhooks.
"""

import json
from functools import partial

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.utils import timezone

from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activities_task import issue_activity
from plane.bgtasks.issue_description_version_task import issue_description_version_task
from plane.bgtasks.webhook_task import model_activity
from plane.utils.host import base_host


class NotMade(Exception):
    """Plane's serializer refused what it was given. `errors` is what it said."""

    def __init__(self, errors):
        super().__init__(json.dumps(errors, cls=DjangoJSONEncoder))
        self.errors = errors


def create_item(project, data):
    """Make one work item in `project` from what Plane's window would send, and return it. The person is the one
    `crum` has, as in Plane's view."""
    body = IssueCreateSerializer(
        data=data,
        context={
            "project_id": project.id,
            "workspace_id": project.workspace_id,
            "default_assignee_id": project.default_assignee_id,
        },
    )
    if not body.is_valid():
        raise NotMade(body.errors)
    return body.save()


def after_create(made, slug, *, notify, epoch=None):
    """Plane's history line, description version and webhook for each `(item, written)`, once the transaction is
    committed. `notify=False` writes the history without Plane's own notices, as for many work items at once. `epoch`
    dates the history, so that what was written later can be told from it."""
    epoch = epoch or int(timezone.now().timestamp())
    transaction.on_commit(partial(_tell_plane, list(made), slug, notify, epoch), robust=True)


def _tell_plane(made, slug, notify, epoch):
    origin = base_host(None, is_app=True)
    for item, written in made:
        item_id, actor = str(item.id), str(item.created_by_id)
        requested = json.dumps(written, cls=DjangoJSONEncoder)
        issue_activity.delay(
            type="issue.activity.created",
            requested_data=requested,
            actor_id=actor,
            issue_id=item_id,
            project_id=str(item.project_id),
            current_instance=None,
            epoch=epoch,
            notification=notify,
            origin=origin,
        )
        issue_description_version_task.delay(updated_issue=requested, issue_id=item_id, user_id=actor, is_creating=True)
        model_activity.delay(
            model_name="issue",
            model_id=item_id,
            requested_data=json.loads(requested),
            current_instance=None,
            actor_id=actor,
            slug=slug,
            origin=origin,
        )
