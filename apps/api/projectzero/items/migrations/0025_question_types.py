# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pz_items', '0024_effort'),
        ('pz_org', '0016_shared_folders'),
    ]

    operations = [
        migrations.AlterField(
            model_name='field',
            name='type',
            field=models.CharField(choices=[('text', 'Text'), ('long_text', 'Long Text'), ('number', 'Number'), ('money', 'Money'), ('date', 'Date'), ('datetime', 'Datetime'), ('dropdown', 'Dropdown'), ('labels', 'Labels'), ('person', 'Person'), ('people', 'People'), ('department', 'Department'), ('email', 'Email'), ('phone', 'Phone'), ('checkbox', 'Checkbox'), ('rating', 'Rating'), ('progress', 'Progress'), ('link', 'Link'), ('file', 'File'), ('files', 'Files'), ('relation', 'Relation'), ('formula', 'Formula')], max_length=10),
        ),
        migrations.AddField(
            model_name='value',
            name='value_department',
            field=models.ForeignKey(db_index=False, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='pz_org.department'),
        ),
    ]
