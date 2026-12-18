# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations

from orgdesk.org.guards import apply_sql, revert_sql


def add_trigger(apps, schema_editor):
    apply_sql(schema_editor, "change_trigger")


def remove_trigger(apps, schema_editor):
    revert_sql(schema_editor, "change_trigger")


class Migration(migrations.Migration):
    """Every change of a work item becomes a job (design 11.5, TK-307)."""

    dependencies = [
        ("od_items", "0007_sticky_pins"),
        ("od_core", "0002_jobs"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]
    operations = [migrations.RunPython(add_trigger, remove_trigger)]
