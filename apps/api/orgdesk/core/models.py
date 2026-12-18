# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.db import models

ORG_SETTINGS_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


class OdModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class OrgSettings(OdModel):
    """One row for the whole organization. The fixed key lets the database refuse a second one."""

    id = models.UUIDField(primary_key=True, default=ORG_SETTINGS_ID, editable=False)
    default_locale = models.CharField(max_length=8, default="en")
    timezone = models.CharField(max_length=64, default="UTC")
    currency = models.CharField(max_length=3, default="USD")
    source_url = models.URLField(blank=True, default="")
    # The working calendar that templates and formulas count working days with. Made at first use (`calendar`).
    default_calendar = models.ForeignKey(
        "od_core.Calendar", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # The first day of the week, Monday being 0. Sunday unless an admin changes it.
    week_starts = models.PositiveSmallIntegerField(default=6)
    # When an admin last saved the working days, so the start values are not taken as confirmed.
    working_days_confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "od_core_org_settings"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=ORG_SETTINGS_ID), name="od_core_org_settings_one_row"),
            models.CheckConstraint(condition=models.Q(week_starts__lte=6), name="od_core_org_settings_week_starts"),
        ]

    @classmethod
    def get(cls):
        return cls.objects.get_or_create(id=ORG_SETTINGS_ID)[0]


class BackupRun(OdModel):
    class Kind(models.TextChoices):
        BACKUP = "backup"
        RESTORE_TEST = "restore_test"

    kind = models.CharField(max_length=16, choices=Kind.choices)
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    ok = models.BooleanField(null=True)
    detail = models.TextField(blank=True, default="")

    class Meta:
        db_table = "od_core_backup_run"
