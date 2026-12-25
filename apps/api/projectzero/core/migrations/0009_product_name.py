# SPDX-License-Identifier: AGPL-3.0-only

"""The product has its name."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("pz_core", "0008_time_zone_of_people"),
    ]
    operations = [
        migrations.AlterField("branding", "product_name", models.CharField(default="ProjectZero", max_length=64)),
    ]
