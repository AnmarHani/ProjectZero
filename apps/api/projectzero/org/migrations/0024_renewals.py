# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [('pz_org', '0023_connections')]

    operations = [
        migrations.AddField(
            'tokensecret',
            'after',
            models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='heirs', to='pz_org.tokensecret'),
        ),
        migrations.AddField('tokensecret', 'used_at', models.DateTimeField(null=True)),
    ]
