# SPDX-License-Identifier: AGPL-3.0-only

from django.db import models

from projectzero.core.models import PzModel


class GoogleSource(PzModel):
    """The form at Google that one of ours was taken from, while answers are still to come from there."""

    form = models.OneToOneField("pz_forms.Form", on_delete=models.CASCADE, related_name="google")
    # The Google account of whoever took it over.
    connection = models.ForeignKey("pz_auto.Connection", null=True, on_delete=models.SET_NULL, related_name="+")
    google_id = models.CharField(max_length=100)
    # Look for new answers every ten minutes. Otherwise the answers are taken once.
    keeps_on = models.BooleanField(default=False)
    # What we made of the questions, and of which version of them. When the draft differs, somebody changed it here.
    revision = models.CharField(max_length=100, blank=True, default="")
    taken = models.JSONField(default=dict)
    # When the newest answer that we have was sent, as Google writes it.
    since = models.CharField(max_length=40, blank=True, default="")
    checked_at = models.DateTimeField(null=True)
    # A code of `flows.problem`, when the last look did not work.
    problem = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        db_table = "pz_form_google"
