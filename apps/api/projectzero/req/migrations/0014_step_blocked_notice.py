# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_req", "0013_targets_missed_before")]
    operations = [
        migrations.AddField(model_name="step", name="blocked_notice_at", field=models.DateTimeField(null=True)),
    ]
