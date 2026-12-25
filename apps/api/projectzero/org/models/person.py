# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import F, Q

from projectzero.org.models.base import OrgModel


class Person(OrgModel):
    """What we know about a user of Plane. Their language is Plane's `profile.language`."""

    id = None
    user = models.OneToOneField("db.User", primary_key=True, on_delete=models.CASCADE, related_name="pz_person")
    manager = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="pz_reports")
    deactivated_at = models.DateTimeField(null=True)
    timezone_chosen = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_org_person"
        constraints = [models.CheckConstraint(condition=~Q(manager=F("user")), name="pz_org_person_not_own_manager")]
