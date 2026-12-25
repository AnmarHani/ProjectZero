# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.utils import timezone

from projectzero.core.models import PzModel


class Job(PzModel):
    """Something to do later, saved in the same transaction as its cause. See `projectzero.core.jobs`."""

    class State(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        DONE = "done"
        FAILED = "failed"

    kind = models.CharField(max_length=64)
    payload = models.JSONField(default=dict)
    run_at = models.DateTimeField(default=timezone.now)
    state = models.CharField(max_length=8, choices=State.choices, default=State.QUEUED)
    started_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=6)
    last_error = models.TextField(blank=True, default="")
    dedupe_key = models.CharField(max_length=255, null=True, blank=True)
    # The chain of automation rules that led to this job.
    chain_id = models.UUIDField(null=True, blank=True)
    depth = models.PositiveSmallIntegerField(default=0)
    rule_id = models.UUIDField(null=True, blank=True)
    # About a personal task: admins see it as "reminder to self" and nothing more.
    private = models.BooleanField(default=False)
    # The access token that started it, as `by_token.via` gives it.
    via = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "pz_core_job"
        indexes = [models.Index(fields=["state", "run_at"], name="pz_core_job_due")]
        constraints = [
            models.UniqueConstraint(
                fields=["dedupe_key"], condition=models.Q(state="queued"), name="pz_core_job_one_queued_per_key"
            )
        ]


class TaskFailure(PzModel):
    """A background task of Plane's that failed. Its arguments are never stored."""

    task_name = models.CharField(max_length=255)
    task_id = models.CharField(max_length=64)
    error = models.TextField(blank=True, default="")
    failed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "pz_core_task_failure"
        indexes = [models.Index(fields=["-failed_at"], name="pz_core_task_failure_newest")]
