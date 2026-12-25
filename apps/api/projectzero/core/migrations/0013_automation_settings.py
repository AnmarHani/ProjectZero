# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pz_core", "0012_first_setup")]
    operations = [
        migrations.AddField("orgsettings", "automation_scripts", models.BooleanField(default=False)),
        migrations.AddField("orgsettings", "automation_web", models.BooleanField(default=True)),
        migrations.AddField("orgsettings", "automation_email_outside", models.BooleanField(default=True)),
    ]
