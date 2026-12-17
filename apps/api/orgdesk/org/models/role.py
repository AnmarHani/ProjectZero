# SPDX-License-Identifier: AGPL-3.0-only

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from orgdesk.org.models.base import NamedModel


class Role(NamedModel):
    """Written by `orgdesk.org.roles`. The built-in ones come from `orgdesk.core.permissions`."""

    # Built-in roles only.
    key = models.CharField(max_length=32, null=True, unique=True)
    place_type = models.CharField(max_length=12)
    # All of them, with those that the level brings.
    permissions = ArrayField(models.TextField())
    # The level in Plane that a project role maps to: 5 guest, 15 member, 20 admin.
    tier = models.PositiveSmallIntegerField(null=True)
    is_builtin = models.BooleanField(default=False)

    class Meta(NamedModel.Meta):
        db_table = "od_org_role"
        constraints = [
            *NamedModel.Meta.constraints,
            models.CheckConstraint(
                condition=Q(place_type__in=("organization", "department"), tier=None)
                | Q(place_type="project", tier__isnull=False, tier__in=(5, 15, 20)),
                name="od_org_role_tier_matches_place",
            ),
            models.CheckConstraint(
                condition=Q(is_builtin=True, key__isnull=False) | Q(is_builtin=False, key=None),
                name="od_org_role_key_is_builtin",
            ),
        ]
