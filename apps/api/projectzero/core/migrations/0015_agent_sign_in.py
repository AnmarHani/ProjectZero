# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_core", "0014_access_tokens")]
    operations = [migrations.AddField("orgsettings", "agent_sign_in", models.BooleanField(default=True))]
