# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_req", "0004_approvals"), ("pz_org", "0009_places")]
    operations = [
        migrations.AddField(
            model_name="requesttype",
            name="folder",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="pz_org.folder"
            ),
        ),
        migrations.AddField(
            model_name="requesttype", name="sort_order", field=models.PositiveIntegerField(default=0)
        ),
    ]
