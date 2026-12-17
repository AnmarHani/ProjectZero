# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from orgdesk.core.models import OdModel
from plane.db.models import Issue


class PersonalTaskManager(models.Manager):
    """A personal task exists for nobody but its owner, so there is no way to ask for tasks without naming one."""

    def get_queryset(self):
        raise RuntimeError("Use PersonalTask.objects.of(user_id)")

    def of(self, user_id):
        return super().get_queryset().filter(owner_id=user_id)


class PersonalTask(OdModel):
    owner = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    title = models.CharField(max_length=255)
    notes = models.TextField(blank=True, default="")
    due_on = models.DateField(null=True)
    priority = models.CharField(max_length=6, choices=Issue.PRIORITY_CHOICES, default="none")
    # [{"text": "Passport", "done": false}]
    checklist = models.JSONField(default=list)
    done_at = models.DateTimeField(null=True)

    objects = PersonalTaskManager()

    class Meta:
        db_table = "od_items_personal_task"
        indexes = [models.Index(fields=["owner", "done_at", "due_on"], name="od_items_personal_task_list")]
