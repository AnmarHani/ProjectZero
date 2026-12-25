# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_core", "0015_agent_sign_in")]
    operations = [
        migrations.AddField("orgsettings", "check_releases", models.BooleanField(default=False)),
        migrations.AddField("orgsettings", "release", models.JSONField(blank=True, default=dict)),
    ]
