# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import F, Q
from django.utils import timezone


def add_existing_people(apps, schema_editor):
    Person = apps.get_model("od_org", "Person")
    now = timezone.now()
    Person.objects.bulk_create(
        Person(user_id=user_id, deactivated_at=None if is_active else now)
        for user_id, is_active in apps.get_model("db", "User")._base_manager.values_list("id", "is_active")
    )


class Migration(migrations.Migration):
    dependencies = [("od_org", "0001_guards_g2_g4"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Person",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="od_person",
                        serialize=False,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                ("deactivated_at", models.DateTimeField(null=True)),
                (
                    "manager",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="od_reports",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "od_org_person",
                "constraints": [
                    models.CheckConstraint(condition=~Q(manager=F("user")), name="od_org_person_not_own_manager")
                ],
            },
        ),
        migrations.RunPython(add_existing_people, migrations.RunPython.noop),
    ]
