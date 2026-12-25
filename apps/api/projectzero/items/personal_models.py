# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from projectzero.core.models import PzModel
from plane.db.models import Issue


class PersonalTaskManager(models.Manager):
    """A personal task exists for nobody but its owner, so there is no way to ask for tasks without naming one."""

    def get_queryset(self):
        raise RuntimeError("Use PersonalTask.objects.of(user_id)")

    def of(self, user_id):
        return super().get_queryset().filter(owner_id=user_id)


class PersonalTask(PzModel):
    owner = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    title = models.CharField(max_length=255)
    notes = models.TextField(blank=True, default="")
    due_on = models.DateField(null=True)
    priority = models.CharField(max_length=6, choices=Issue.PRIORITY_CHOICES, default="none")
    # [{"text": "Passport", "done": false}]
    checklist = models.JSONField(default=list)
    remind_at = models.DateTimeField(null=True)
    reminded_at = models.DateTimeField(null=True)
    # A rule of `projectzero.items.repeat`. It needs `due_on`.
    repeat = models.JSONField(null=True)
    done_at = models.DateTimeField(null=True)
    # The task that was made when this one was done, if it repeats.
    next = models.OneToOneField("self", null=True, on_delete=models.SET_NULL, related_name="+")

    objects = PersonalTaskManager()

    class Meta:
        db_table = "pz_items_personal_task"
        indexes = [models.Index(fields=["owner", "done_at", "due_on"], name="pz_items_personal_task_list")]
