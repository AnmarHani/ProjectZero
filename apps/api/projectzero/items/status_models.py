# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from django.db import models
from django.db.models import Q

from projectzero.items.field_models import Named

GROUPS = ("backlog", "unstarted", "started", "blocked", "completed", "cancelled")


class StatusSet(Named):
    scope_type = models.CharField(max_length=12)
    department = models.ForeignKey("pz_org.Department", null=True, on_delete=models.CASCADE, related_name="+")
    project = models.ForeignKey("db.Project", null=True, on_delete=models.CASCADE, related_name="+")
    is_standard = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_status_set"
        constraints = [
            models.CheckConstraint(
                condition=Q(scope_type="organization", department=None, project=None)
                | Q(scope_type="department", department__isnull=False, project=None)
                | Q(scope_type="project", department=None, project__isnull=False, is_standard=False),
                name="pz_status_set_scope",
            ),
            models.UniqueConstraint(
                fields=["scope_type"], condition=Q(is_standard=True, scope_type="organization"), name="pz_standard_set"
            ),
            models.UniqueConstraint(
                fields=["department"], condition=Q(is_standard=True), name="pz_department_standard_set"
            ),
            models.UniqueConstraint(fields=["project"], name="pz_legacy_project_set"),
        ]


class Status(Named):
    set = models.ForeignKey(StatusSet, on_delete=models.CASCADE, related_name="statuses")
    group = models.CharField(max_length=20)
    color = models.CharField(max_length=255)
    sort_order = models.FloatField()
    is_default = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_items_status"
        ordering = ["sort_order", "id"]
        constraints = [models.CheckConstraint(condition=Q(group__in=GROUPS), name="pz_status_group")]


class ProjectStatusSet(models.Model):
    project = models.OneToOneField("db.Project", primary_key=True, on_delete=models.CASCADE, related_name="+")
    set = models.ForeignKey(StatusSet, on_delete=models.RESTRICT, related_name="users_of_set")

    class Meta:
        db_table = "pz_items_project_status_set"


class StateLink(models.Model):
    state = models.OneToOneField("db.State", primary_key=True, on_delete=models.CASCADE, related_name="pz_status")
    status = models.ForeignKey(Status, on_delete=models.RESTRICT, related_name="copies")

    class Meta:
        db_table = "pz_items_state_link"
