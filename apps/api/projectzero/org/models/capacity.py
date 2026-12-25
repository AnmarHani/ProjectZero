# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import Q

from projectzero.org.models.base import OrgModel


class Capacity(OrgModel):
    """The hours a week that a person works from a day on. Without a row it is the organization's working week, and
    a row with no hours says that it is that again."""

    person = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    hours_per_week = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    starts_on = models.DateField()

    class Meta:
        db_table = "pz_org_capacity"
        constraints = [
            models.UniqueConstraint(fields=["person", "starts_on"], name="pz_org_capacity_once"),
            models.CheckConstraint(
                condition=Q(hours_per_week=None) | Q(hours_per_week__gte=0, hours_per_week__lte=168),
                name="pz_org_capacity_in_a_week",
            ),
        ]
