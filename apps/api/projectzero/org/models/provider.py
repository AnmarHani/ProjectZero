# SPDX-License-Identifier: AGPL-3.0-only

from django.contrib.postgres.fields import ArrayField
from django.db import models

from projectzero.core.models import PzModel


class Provider(PzModel):
    """A way to sign in. Written by `projectzero.org.signin_settings`, which also knows what Plane keeps about it."""

    class Name(models.TextChoices):
        GOOGLE = "google"
        PASSWORD = "password"

    provider = models.CharField(max_length=32, unique=True, choices=Name.choices)
    # As it was saved here last. The console can change it too, so `signin_settings.get` reads it from Plane's table.
    enabled = models.BooleanField(default=False)
    allowed_domains = ArrayField(models.CharField(max_length=253), default=list)
    # What a method needs that Plane has no place for. Nothing yet for these two, and never a secret.
    settings = models.JSONField(default=dict)
    last_test_at = models.DateTimeField(null=True)
    last_test_ok = models.BooleanField(null=True)
    # `signin.<this>` explains why the last test failed.
    last_test_problem = models.CharField(max_length=32, blank=True, default="")
    # Of the settings that the last test was about. With others it says nothing.
    tested_hash = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        db_table = "pz_org_provider"
