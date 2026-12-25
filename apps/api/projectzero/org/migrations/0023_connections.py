# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pz_org', '0022_service_accounts'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField('token', 'program', models.JSONField(null=True)),
        migrations.AddField('tokensecret', 'renews', models.BooleanField(default=False)),
        migrations.CreateModel(
            name='Program',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('name', models.CharField(max_length=100)),
                ('returns', models.JSONField()),
                ('used_at', models.DateTimeField(null=True)),
            ],
            options={'db_table': 'pz_org_program'},
        ),
        migrations.CreateModel(
            name='ConnectCode',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('digest', models.CharField(max_length=64, unique=True)),
                ('program', models.JSONField()),
                ('areas', models.JSONField()),
                ('places', models.JSONField(null=True)),
                ('expires_at', models.DateTimeField(null=True)),
                ('address', models.TextField()),
                ('challenge', models.CharField(max_length=43)),
                ('ends_at', models.DateTimeField()),
                ('used_at', models.DateTimeField(null=True)),
                ('account', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to=settings.AUTH_USER_MODEL)),
                ('token', models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='pz_org.token')),
            ],
            options={'db_table': 'pz_org_connect_code'},
        ),
    ]
