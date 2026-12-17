# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('od_core', '0002_jobs'),
    ]

    operations = [
        migrations.CreateModel(
            name='Email',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('recipient', models.TextField(blank=True, default='')),
                ('kind', models.CharField(max_length=64)),
                ('locale', models.CharField(blank=True, default='', max_length=8)),
                ('message', models.TextField(blank=True, default='')),
                ('state', models.CharField(choices=[('queued', 'Queued'), ('sent', 'Sent'), ('failed', 'Failed')], default='queued', max_length=8)),
                ('attempts', models.PositiveSmallIntegerField(default=0)),
                ('last_error_plain', models.CharField(blank=True, default='', max_length=64)),
                ('last_error_raw', models.TextField(blank=True, default='')),
                ('sent_at', models.DateTimeField(blank=True, null=True)),
                ('private', models.BooleanField(default=False)),
            ],
            options={
                'db_table': 'od_core_email',
                'indexes': [models.Index(fields=['state', 'created_at'], name='od_core_email_state')],
            },
        ),
    ]
