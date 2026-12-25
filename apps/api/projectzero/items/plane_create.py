# SPDX-License-Identifier: AGPL-3.0-only

"""Making a work item the way Plane's own window makes one, for code that makes them without that window: templates,
imports and meetings.

    with crum.impersonate(person):
        item = create_item(project, {"name": "Order a laptop", "parent_id": str(parent.id)})
    after_create([(item, written)], project.workspace.slug, notify=False)

`create_item` runs in the caller's transaction and makes the work item with its assignees and labels, through Plane's
`IssueCreateSerializer`, with the context its view gives it. `after_create` starts, once the transaction is committed,
what Plane's view starts after a save: the history line, the first version of the description and the webhooks.
`after_delete` does so for work items that are taken back, and `seals` tells before whether somebody changed them.
"""

import json
from collections import defaultdict
from functools import partial
from hashlib import sha256

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.utils import timezone

from projectzero.items.effort_models import Effort
from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activities_task import issue_activity
from plane.bgtasks.issue_description_version_task import issue_description_version_task
from plane.bgtasks.webhook_task import model_activity
from plane.db.models import CycleIssue, Issue, IssueAssignee, IssueLabel, ModuleIssue
from plane.utils.host import base_host


# What people change on a work item itself, and what stands beside it.
OWN = (
    "project_id",
    "name",
    "description_html",
    "state_id",
    "priority",
    "start_date",
    "target_date",
    "parent_id",
    "type_id",
    "point",
    "estimate_point_id",
    "sort_order",
    "is_draft",
    "archived_at",
)
BESIDE = (
    (IssueAssignee, "assignee_id"),
    (IssueLabel, "label_id"),
    (CycleIssue, "cycle_id"),
    (ModuleIssue, "module_id"),
    (Effort, "minutes"),
)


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
            "pz_resolved_type": True,
            "workspace_id": project.workspace_id,
            "default_assignee_id": project.default_assignee_id,
        },
    )
    if not body.is_valid():
        raise NotMade(body.errors)
    return body.save()


def seals(issue_ids):
    """`{item id: digest}` of what people can change on these work items, to compare later. `updated_at` cannot tell:
    Plane's task for the history line of a new work item moves it, whenever a worker gets to it. Values of custom
    fields are not in it, `projectzero.items.values` knows when they were written."""
    beside = defaultdict(list)
    for model, column in BESIDE:
        rows = model.objects.filter(issue__in=issue_ids).order_by(column).values_list("issue_id", column)
        for issue_id, value in rows:
            beside[issue_id].append((model.__name__, value))
    return {
        id: sha256(json.dumps([own, beside[id]], cls=DjangoJSONEncoder).encode()).hexdigest()
        for id, *own in Issue.objects.filter(id__in=issue_ids).values_list("id", *OWN)
    }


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


def after_delete(issue_ids, actor_id, project_id):
    """Plane's history line for each work item that was taken back, once the transaction is committed."""
    ids = [str(id) for id in issue_ids]
    transaction.on_commit(partial(_tell_plane_deleted, ids, str(actor_id), str(project_id)), robust=True)


def _tell_plane_deleted(issue_ids, actor, project_id):
    origin, epoch = base_host(None, is_app=True), int(timezone.now().timestamp())
    for issue_id in issue_ids:
        issue_activity.delay(
            type="issue.activity.deleted",
            requested_data=json.dumps({"issue_id": issue_id}),
            actor_id=actor,
            issue_id=issue_id,
            project_id=project_id,
            current_instance={},
            epoch=epoch,
            notification=False,
            origin=origin,
            subscriber=False,
        )
