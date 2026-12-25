# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import models

ORG_SETTINGS_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


class PzModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class OrgSettings(PzModel):
    """One row for the whole organization. The fixed key lets the database refuse a second one."""

    id = models.UUIDField(primary_key=True, default=ORG_SETTINGS_ID, editable=False)
    default_locale = models.CharField(max_length=8, default="en")
    timezone = models.CharField(max_length=64, default="UTC")
    currency = models.CharField(max_length=3, default="USD")
    source_url = models.URLField(blank=True, default="")
    # The working calendar that templates and formulas count working days with. Made at first use (`calendar`).
    default_calendar = models.ForeignKey(
        "pz_core.Calendar", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # The first day of the week, Monday being 0. Sunday unless an admin changes it.
    week_starts = models.PositiveSmallIntegerField(default=6)
    # When an admin last saved the working days, so the start values are not taken as confirmed.
    working_days_confirmed_at = models.DateTimeField(null=True, blank=True)
    # How far the setup guide is, see `projectzero.org.setup_guide`.
    setup = models.JSONField(default=dict, blank=True)
    # What automations may do: run scripts, call other services, and write emails to people outside.
    automation_scripts = models.BooleanField(default=False)
    automation_web = models.BooleanField(default=True)
    automation_email_outside = models.BooleanField(default=True)
    # Whether people may work with access tokens of their own, and for how many days one may last. None for any time.
    personal_tokens = models.BooleanField(default=True)
    personal_token_days = models.PositiveSmallIntegerField(null=True, blank=True)
    # Whether AI agents may be let in by signing in. It needs `personal_tokens`, see `projectzero.org.connect`.
    agent_sign_in = models.BooleanField(default=True)
    # Whether the server asks once a day for a newer version, and what it was told last, see `projectzero.org.server`.
    check_releases = models.BooleanField(default=False)
    release = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "pz_core_org_settings"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=ORG_SETTINGS_ID), name="pz_core_org_settings_one_row"),
            models.CheckConstraint(condition=models.Q(week_starts__lte=6), name="pz_core_org_settings_week_starts"),
        ]

    @classmethod
    def get(cls):
        return cls.objects.get_or_create(id=ORG_SETTINGS_ID)[0]


class BackupRun(PzModel):
    class Kind(models.TextChoices):
        BACKUP = "backup"
        RESTORE_TEST = "restore_test"

    kind = models.CharField(max_length=16, choices=Kind.choices)
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    ok = models.BooleanField(null=True)
    detail = models.TextField(blank=True, default="")

    class Meta:
        db_table = "pz_core_backup_run"
