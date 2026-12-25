# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import models
from django.utils import timezone


class TeamWork(models.Model):
    """The optional team of a task or request. This association never confers access."""

    issue = models.OneToOneField("db.Issue", primary_key=True, on_delete=models.CASCADE, related_name="pz_team_work")
    team = models.ForeignKey("pz_org.Team", on_delete=models.PROTECT, related_name="+")
    given_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    given_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "pz_items_team_work"
