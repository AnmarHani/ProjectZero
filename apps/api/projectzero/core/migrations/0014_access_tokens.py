# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_core", "0013_automation_settings")]
    operations = [
        migrations.AddField("orgsettings", "personal_tokens", models.BooleanField(default=True)),
        migrations.AddField("orgsettings", "personal_token_days", models.PositiveSmallIntegerField(blank=True, null=True)),
        migrations.AddField("auditentry", "via", models.JSONField(null=True)),
        migrations.AddField("job", "via", models.JSONField(blank=True, null=True)),
    ]
