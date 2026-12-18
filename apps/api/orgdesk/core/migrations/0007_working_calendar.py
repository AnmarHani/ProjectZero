# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("od_core", "0006_branding"),
    ]

    operations = [
        migrations.CreateModel(
            name="Holiday",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("on_date", models.DateField()),
                ("name_en", models.CharField(blank=True, default="", max_length=100)),
                ("name_ar", models.CharField(blank=True, default="", max_length=100)),
            ],
            options={
                "db_table": "od_core_holiday",
            },
        ),
        migrations.AddField(
            model_name="orgsettings",
            name="week_starts",
            field=models.PositiveSmallIntegerField(default=6),
        ),
        migrations.AddField(
            model_name="orgsettings",
            name="working_days_confirmed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="Calendar",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name_en", models.CharField(blank=True, default="", max_length=100)),
                ("name_ar", models.CharField(blank=True, default="", max_length=100)),
                ("timezone", models.CharField(default="UTC", max_length=64)),
                ("week", models.JSONField(default=list)),
            ],
            options={
                "db_table": "od_core_calendar",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("name_ar", ""), ("name_en", ""), _negated=True),
                        name="od_core_calendar_has_a_name",
                    )
                ],
            },
        ),
        migrations.AddField(
            model_name="orgsettings",
            name="default_calendar",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to="od_core.calendar",
            ),
        ),
        migrations.AddConstraint(
            model_name="orgsettings",
            constraint=models.CheckConstraint(
                condition=models.Q(("week_starts__lte", 6)),
                name="od_core_org_settings_week_starts",
            ),
        ),
        migrations.AddField(
            model_name="holiday",
            name="calendar",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="holidays",
                to="od_core.calendar",
            ),
        ),
        migrations.AddConstraint(
            model_name="holiday",
            constraint=models.UniqueConstraint(fields=("calendar", "on_date"), name="od_core_holiday_one_a_day"),
        ),
        migrations.AddConstraint(
            model_name="holiday",
            constraint=models.CheckConstraint(
                condition=models.Q(("name_ar", ""), ("name_en", ""), _negated=True),
                name="od_core_holiday_has_a_name",
            ),
        ),
    ]
