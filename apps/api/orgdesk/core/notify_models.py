# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from orgdesk.core.models import OdModel


class NotifyPref(OdModel):
    """Where a person wants one kind of notice. Without a row they get it in both places."""

    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=64)
    in_app = models.BooleanField(default=True)
    email = models.BooleanField(default=True)

    class Meta:
        db_table = "od_core_notify_pref"
        constraints = [models.UniqueConstraint(fields=["user", "kind"], name="od_core_notify_pref_one_per_kind")]
