# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Flows that start when somebody comments on a task."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from projectzero.auto.events import project_items
from projectzero.auto.flow import data, steps, triggers
from projectzero.auto.flow.steps import Field
from projectzero.auto.flow.tasks import SAMPLE_TASK
from projectzero.core.permissions import PROJECT
from plane.db.models import IssueComment

COMMENTED = "task_commented"


@receiver(post_save, sender=IssueComment, dispatch_uid="pz_auto_comment")
def _commented(sender, instance, created, **kwargs):
    if not created or not triggers.live(COMMENTED).exists():
        return
    if not project_items().filter(pk=instance.issue_id).exists():
        return
    chain = triggers.chain_here()
    detail = {"comment": str(instance.id), "by_person": chain is None}
    triggers.fire(COMMENTED, (PROJECT, instance.project_id), instance.issue_id, detail, chain=chain)


def _load(ctx, event):
    rows = IssueComment.objects.filter(issue=ctx.run.issue_id).select_related("actor").order_by("-created_at")
    comment = (rows.filter(id=event["comment"]) if event else rows).first()
    if event and not comment:
        return None
    found = {"text": comment.comment_stripped, "by": data.person(comment.actor)} if comment else SAMPLE["comment"]
    return triggers._task(ctx, {"comment": found})


SAMPLE = {"task": SAMPLE_TASK, "comment": {"text": "Is this ready?", "by": triggers.SAMPLE_PERSON}}
steps.register_trigger(
    COMMENTED,
    icon="message-circle",
    fields=(triggers.WHERE, Field("by_people_only", "switch", default=True)),
    about="task",
    load=_load,
    matches=lambda params, detail: detail["by_person"] or not params["by_people_only"],
    sample=SAMPLE,
)
