# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q


class Effort(models.Model):
    """How long a work item should take. The estimate points of a project stand beside it and stay as they are."""

    issue = models.OneToOneField("db.Issue", primary_key=True, on_delete=models.CASCADE, related_name="pz_effort")
    minutes = models.PositiveIntegerField()

    class Meta:
        db_table = "pz_items_effort"
        constraints = [models.CheckConstraint(condition=Q(minutes__gt=0), name="pz_items_effort_positive")]
