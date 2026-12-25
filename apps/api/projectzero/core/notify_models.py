# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from projectzero.core.models import PzModel


class NotifyPref(PzModel):
    """Where a person wants one kind of notice. Without a row they get it in both places."""

    user = models.ForeignKey("db.User", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=64)
    in_app = models.BooleanField(default=True)
    email = models.BooleanField(default=True)

    class Meta:
        db_table = "pz_core_notify_pref"
        constraints = [models.UniqueConstraint(fields=["user", "kind"], name="pz_core_notify_pref_one_per_kind")]


class EmailRule(PzModel):
    """Whether notices of one kind also go by email. Without a row it is as `email_rules` starts with."""

    class State(models.TextChoices):
        OFF = "off"
        OPTIONAL = "optional"
        REQUIRED = "required"

    kind = models.CharField(max_length=64, unique=True)
    state = models.CharField(max_length=8, choices=State.choices)

    class Meta:
        db_table = "pz_core_email_rule"
