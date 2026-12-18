# SPDX-License-Identifier: AGPL-3.0-only

"""People who were left on UTC get the organization's time zone (TK-405). Plane gave every new account UTC, so for
most of them it was never a choice. Whoever chose UTC on purpose cannot be told apart, and can set it back on their
profile."""

from django.db import migrations

from orgdesk.core.zones import move_people


def forwards(apps, schema_editor):
    settings = apps.get_model("od_core", "OrgSettings").objects.first()
    workspace = apps.get_model("db", "Workspace").objects.order_by("created_at").first()
    zone = (settings and settings.timezone) or (workspace and workspace.timezone)
    if zone and zone != "UTC":
        move_people(apps.get_model("db", "User"), "UTC", zone)


class Migration(migrations.Migration):
    dependencies = [
        ("od_core", "0007_working_calendar"),
    ]
    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
