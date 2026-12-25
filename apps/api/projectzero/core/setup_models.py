# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import models

from projectzero.core.models import PzModel

SETUP_CODE_ID = uuid.UUID("00000000-0000-4000-8000-000000000003")


class SetupCode(PzModel):
    """The code that lets the first person in. One row at most, and none once the organization has an Owner."""

    id = models.UUIDField(primary_key=True, default=SETUP_CODE_ID, editable=False)
    code_hash = models.CharField(max_length=64)
    # Wrong tries of everybody together since the last lock.
    wrong = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "pz_core_setup_code"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=SETUP_CODE_ID), name="pz_core_setup_code_one_row"),
        ]
