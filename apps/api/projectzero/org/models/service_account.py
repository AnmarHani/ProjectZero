# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from projectzero.org.models.base import OrgModel


class ServiceAccount(OrgModel):
    """An account that programs work with and nobody signs in to. Its name, its picture and whether it is paused are
    in its row in Plane, which stays when it is deleted: that row names what the account has made."""

    id = None
    user = models.OneToOneField(
        "db.User", primary_key=True, on_delete=models.CASCADE, related_name="pz_service_account"
    )
    purpose = models.CharField(max_length=500)
    # Looks after what it sends. Without one who still works here, those who manage service accounts do.
    responsible = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+")
    made_by = models.ForeignKey("db.User", null=True, on_delete=models.SET_NULL, related_name="+", db_index=False)
    deleted_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "pz_org_service_account"
