# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from django.db.models import F, Q

from orgdesk.org.models.base import OrgModel


class Person(OrgModel):
    """What we know about a user of Plane. Their language is Plane's `profile.language`."""

    id = None
    user = models.OneToOneField("db.User", primary_key=True, on_delete=models.CASCADE, related_name="od_person")
    manager = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="od_reports")
    deactivated_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "od_org_person"
        constraints = [models.CheckConstraint(condition=~Q(manager=F("user")), name="od_org_person_not_own_manager")]
