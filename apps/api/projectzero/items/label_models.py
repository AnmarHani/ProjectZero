# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from django.db import models
from django.db.models import Q

from projectzero.items.field_models import Named


class SharedLabel(Named):
    scope_type = models.CharField(max_length=12)
    department = models.ForeignKey("pz_org.Department", null=True, on_delete=models.CASCADE, related_name="+")
    color = models.CharField(max_length=255)

    class Meta:
        db_table = "pz_items_label"
        constraints = [
            models.CheckConstraint(
                condition=Q(scope_type="organization", department=None)
                | Q(scope_type="department", department__isnull=False),
                name="pz_shared_label_scope",
            ),
            models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_shared_label_has_name"),
        ]


class LabelLink(models.Model):
    label = models.OneToOneField("db.Label", primary_key=True, on_delete=models.CASCADE, related_name="pz_shared")
    shared_label = models.ForeignKey(SharedLabel, on_delete=models.CASCADE, related_name="copies")

    class Meta:
        db_table = "pz_items_label_link"
