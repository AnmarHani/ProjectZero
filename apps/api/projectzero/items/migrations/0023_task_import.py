# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('db', '0125_reset_project_deploy_board_identity'),
        ('pz_items', '0022_dashboard_number_lookup'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='TaskImport',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('state', models.CharField(choices=[('draft', 'Draft'), ('queued', 'Queued'), ('running', 'Running'), ('done', 'Done'), ('undoing', 'Undoing'), ('undone', 'Undone')], default='draft', max_length=7)),
                ('file_name', models.CharField(max_length=255)),
                ('mapping', models.JSONField(default=dict)),
                ('automations', models.BooleanField(default=False)),
                ('counts', models.JSONField(default=dict)),
                ('problems', models.JSONField(default=list)),
                ('finished_at', models.DateTimeField(null=True)),
                ('undone_at', models.DateTimeField(null=True)),
                ('file', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='db.fileasset')),
                ('person', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to=settings.AUTH_USER_MODEL)),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='db.project')),
            ],
            options={
                'db_table': 'pz_items_import',
                'indexes': [models.Index(fields=['person', 'project', '-created_at'], name='pz_items_import_mine')],
            },
        ),
        migrations.CreateModel(
            name='TaskImportRow',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('row', models.PositiveIntegerField()),
                ('seal', models.CharField(max_length=64)),
                ('epoch', models.BigIntegerField()),
                ('kept', models.BooleanField(default=False)),
                ('issue', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='db.issue')),
                ('task_import', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='rows', to='pz_items.taskimport')),
            ],
            options={
                'db_table': 'pz_items_import_row',
                'constraints': [models.UniqueConstraint(models.F('task_import'), models.F('row'), name='pz_items_import_row_once')],
            },
        ),
    ]
