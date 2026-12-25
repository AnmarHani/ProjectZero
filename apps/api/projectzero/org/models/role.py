# SPDX-License-Identifier: AGPL-3.0-only

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from projectzero.org.models.base import NamedModel


class Role(NamedModel):
    """Written by `projectzero.org.roles`. The built-in ones come from `projectzero.core.permissions`. A role has no
    kind of place: the same role may be given anywhere, and each of its keys acts where the catalogue says."""

    # Built-in roles only.
    key = models.CharField(max_length=32, null=True, unique=True)
    permissions = ArrayField(models.TextField())
    # The level in Plane that it gives in a project, 5 guest, 15 member or 20 admin, as `permissions.tier_of` works it
    # out from the keys. None without a project key.
    tier = models.PositiveSmallIntegerField(null=True)
    is_builtin = models.BooleanField(default=False)

    class Meta(NamedModel.Meta):
        db_table = "pz_org_role"
        constraints = [
            *NamedModel.Meta.constraints,
            models.CheckConstraint(
                condition=Q(tier=None) | Q(tier__in=(5, 15, 20)), name="pz_org_role_tier_is_a_level"
            ),
            models.CheckConstraint(
                condition=Q(is_builtin=True, key__isnull=False) | Q(is_builtin=False, key=None),
                name="pz_org_role_key_is_builtin",
            ),
        ]
