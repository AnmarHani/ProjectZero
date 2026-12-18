# SPDX-License-Identifier: AGPL-3.0-only

"""A name for queries from an item to its values, for grouping lists by fields (TK-208). No change in the database."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("od_items", "0012_meeting_questions")]
    operations = [
        migrations.AlterField(
            model_name="value",
            name="issue",
            field=models.ForeignKey(
                db_index=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                related_query_name="od_value",
                to="db.issue",
            ),
        ),
    ]
