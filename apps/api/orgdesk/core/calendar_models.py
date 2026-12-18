# SPDX-License-Identifier: AGPL-3.0-only

"""The organization's working calendar: which days are worked and which days are holidays (design 9.1, 11.14)."""

from django.db import models

from orgdesk.core.models import OdModel

# Monday is 0, as in Python. Each day holds its working hours as pairs of "HH:MM"; a day without hours is a day off.
DAYS = 7


def _named(prefix):
    return models.CheckConstraint(condition=~models.Q(name_en="", name_ar=""), name=f"{prefix}_has_a_name")


class Calendar(OdModel):
    name_en = models.CharField(max_length=100, blank=True, default="")
    name_ar = models.CharField(max_length=100, blank=True, default="")
    timezone = models.CharField(max_length=64, default="UTC")
    # Seven lists, Monday first, of ["09:00", "17:00"] pairs.
    week = models.JSONField(default=list)

    class Meta:
        db_table = "od_core_calendar"
        constraints = [_named("od_core_calendar")]


class Holiday(OdModel):
    calendar = models.ForeignKey(Calendar, on_delete=models.CASCADE, related_name="holidays")
    on_date = models.DateField()
    name_en = models.CharField(max_length=100, blank=True, default="")
    name_ar = models.CharField(max_length=100, blank=True, default="")

    class Meta:
        db_table = "od_core_holiday"
        constraints = [
            models.UniqueConstraint(fields=["calendar", "on_date"], name="od_core_holiday_one_a_day"),
            _named("od_core_holiday"),
        ]
