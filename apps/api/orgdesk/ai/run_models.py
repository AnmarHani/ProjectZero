# SPDX-License-Identifier: AGPL-3.0-only

"""What a confirmed plan did, for a day: so that it runs once. `docs/design.md` 11.13, "Tables".

A row holds a number, a kind, an ID and a time, and never a title or a text. For a personal task it holds only the
number, because nothing about a personal task is recorded.
"""

from django.db import models


class Run(models.Model):
    # The ID of the plan, as it was signed.
    id = models.UUIDField(primary_key=True)
    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "od_ai_run"
        indexes = [models.Index(fields=["user", "created_at"], name="od_ai_run_newest")]


class RunStep(models.Model):
    run = models.ForeignKey(Run, on_delete=models.CASCADE, related_name="steps")
    n = models.PositiveSmallIntegerField()
    # Of the thing that was made, such as "item". Empty for a personal task.
    kind = models.CharField(max_length=20, blank=True, default="")
    thing_id = models.UUIDField(null=True)
    project_id = models.UUIDField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "od_ai_run_step"
        constraints = [models.UniqueConstraint(fields=["run", "n"], name="od_ai_run_step_once")]
