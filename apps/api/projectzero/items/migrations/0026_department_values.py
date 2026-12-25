# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ('pz_items', '0025_question_types'),
    ]

    operations = [
        AddIndexConcurrently(
            model_name='value',
            index=models.Index('field', 'value_department', include=['issue'], name='pz_items_value_by_department'),
        ),
    ]
