# SPDX-License-Identifier: AGPL-3.0-only

from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone


class AuditEntry(models.Model):
    """Who did what, and when. Written by `projectzero.core.audit.record`, then never changed: guard G5 sees to that.

    IDs are plain values. A reference would let the deletion of a person or a project reach the log.
    """

    id = models.BigAutoField(primary_key=True)
    at = models.DateTimeField(default=timezone.now)
    actor_id = models.UUIDField(null=True)
    actor_name = models.CharField(max_length=255, blank=True, default="")
    rule_id = models.UUIDField(null=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=32)
    target_id = models.CharField(max_length=64, blank=True, default="")
    # A number such as IT-142, never a title.
    target_ref = models.CharField(max_length=64, blank=True, default="")
    department_id = models.UUIDField(null=True)
    project_id = models.UUIDField(null=True)
    private = models.BooleanField(default=False)
    ai_assisted = models.BooleanField(default=False)
    # The ID and the name of the access token that did it, also through a job that it started.
    via = models.JSONField(null=True)
    ip = models.GenericIPAddressField(null=True)
    user_agent = models.CharField(max_length=255, blank=True, default="")
    before = models.JSONField(null=True, encoder=DjangoJSONEncoder)
    after = models.JSONField(null=True, encoder=DjangoJSONEncoder)
    reason = models.TextField(blank=True, default="")

    class Meta:
        db_table = "pz_core_audit"
        indexes = [
            models.Index(fields=["at"], name="pz_core_audit_at"),
            models.Index(fields=["actor_id", "at"], name="pz_core_audit_actor"),
            models.Index(fields=["action", "at"], name="pz_core_audit_action"),
            models.Index(fields=["target_type", "target_id"], name="pz_core_audit_target"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("An audit entry is never changed")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("An audit entry is never deleted")
