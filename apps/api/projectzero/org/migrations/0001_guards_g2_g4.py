# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations

from projectzero.org.guards import apply_sql, revert_sql


def make_data_fit(apps, schema_editor):
    """`_base_manager` also reaches rows that Plane only marked as deleted."""

    def rows(model):
        return apps.get_model("db", model)._base_manager

    rows("Project").update(network=0, guest_view_all_features=True)
    # Switched off, not deleted: both reach data past our access rules.
    rows("Webhook").update(is_active=False)
    rows("APIToken").update(is_active=False)
    rows("DeployBoard").all().delete()


def add_guards(apps, schema_editor):
    apply_sql(schema_editor, "guard_g2")
    apply_sql(schema_editor, "guard_g4")


def remove_guards(apps, schema_editor):
    revert_sql(schema_editor, "guard_g4")
    revert_sql(schema_editor, "guard_g2")


class Migration(migrations.Migration):
    initial = True
    dependencies = [("db", "0125_reset_project_deploy_board_identity"), ("pz_core", "0001_initial")]
    operations = [
        migrations.RunPython(make_data_fit, migrations.RunPython.noop),
        migrations.RunPython(add_guards, remove_guards),
    ]
