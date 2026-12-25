# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import models


class Dependency(models.Model):
    """Scheduling details for a Plane blocker. An ordinary blocker defaults to finish-to-start without delay."""

    class Kind(models.TextChoices):
        FINISH_START = "FS"
        START_START = "SS"
        FINISH_FINISH = "FF"
        START_FINISH = "SF"

    relation = models.OneToOneField(
        "db.IssueRelation", primary_key=True, on_delete=models.CASCADE, related_name="pz_dependency"
    )
    kind = models.CharField(max_length=2, choices=Kind.choices)
    delay = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "pz_proj_dependency"
