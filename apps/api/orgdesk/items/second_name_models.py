# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from orgdesk.core.models import OdModel


class SecondName(OdModel):
    """The Arabic name of something that has one `name` in Plane. No foreign key, because `kind` says which table."""

    # One of `second_names.KINDS`.
    kind = models.CharField(max_length=16)
    thing_id = models.UUIDField()
    name_ar = models.CharField(max_length=255)

    class Meta:
        db_table = "od_items_second_name"
        constraints = [models.UniqueConstraint(fields=["kind", "thing_id"], name="od_items_second_name_once")]
