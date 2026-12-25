# SPDX-License-Identifier: AGPL-3.0-only

from django.contrib.postgres.fields import ArrayField
from django.db import models

from projectzero.core.models import PzModel


class Totp(PzModel):
    """The second factor of the console's account. Written by `projectzero.org.totp`."""

    id = None
    user = models.OneToOneField("db.User", primary_key=True, on_delete=models.CASCADE, related_name="pz_totp")
    secret_encrypted = models.TextField()
    # From then on the code is asked for. Sessions of the console are bound to it, so a new factor ends the older ones.
    confirmed_at = models.DateTimeField()
    recovery_hashes = ArrayField(models.CharField(max_length=64), default=list)
    # The 30 seconds whose code was used last. That code and older ones are over.
    last_step = models.BigIntegerField(default=0)

    class Meta:
        db_table = "pz_org_totp"
