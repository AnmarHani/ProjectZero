# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations

from orgdesk.org.guards import apply_sql, revert_sql


def add_trigger(apps, schema_editor):
    apply_sql(schema_editor, "formula_parent")


def remove_trigger(apps, schema_editor):
    revert_sql(schema_editor, "formula_parent")


class Migration(migrations.Migration):
    """Recalculate the old parent when a sub-item is moved away or deleted (FR-19.3, design 8.2)."""

    dependencies = [
        ("od_items", "0013_value_query_name"),
        ("od_core", "0002_jobs"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]
    operations = [migrations.RunPython(add_trigger, remove_trigger)]
