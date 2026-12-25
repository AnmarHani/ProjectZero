# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models
from projectzero.core.models import PzModel


class Email(PzModel):
    """What became of one email. Admins see whom it was for, its kind, the time and the error, never the text."""

    class State(models.TextChoices):
        QUEUED = "queued"
        SENT = "sent"
        FAILED = "failed"

    recipient = models.TextField(blank=True, default="")
    kind = models.CharField(max_length=64)
    locale = models.CharField(max_length=8, blank=True, default="")
    # Plane's emails cannot be written again, so they are kept, encrypted, until they are delivered. Ours can.
    message = models.TextField(blank=True, default="")
    state = models.CharField(max_length=8, choices=State.choices, default=State.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    # A key of the catalogue `mail`, so that every admin reads the reason in their own language.
    last_error_plain = models.CharField(max_length=64, blank=True, default="")
    last_error_raw = models.TextField(blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)
    # About a personal task: listed as "reminder to self", without a recipient.
    private = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_core_email"
        indexes = [models.Index(fields=["state", "created_at"], name="pz_core_email_state")]
