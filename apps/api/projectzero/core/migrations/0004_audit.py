# SPDX-License-Identifier: AGPL-3.0-only

import django.core.serializers.json
import django.utils.timezone
from django.db import migrations, models

from projectzero.org.guards import apply_sql, revert_sql


class Migration(migrations.Migration):

    dependencies = [
        ('pz_core', '0003_email'),
    ]

    operations = [
        migrations.CreateModel(
            name='AuditEntry',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('at', models.DateTimeField(default=django.utils.timezone.now)),
                ('actor_id', models.UUIDField(null=True)),
                ('actor_name', models.CharField(blank=True, default='', max_length=255)),
                ('rule_id', models.UUIDField(null=True)),
                ('action', models.CharField(max_length=64)),
                ('target_type', models.CharField(max_length=32)),
                ('target_id', models.CharField(blank=True, default='', max_length=64)),
                ('target_ref', models.CharField(blank=True, default='', max_length=64)),
                ('department_id', models.UUIDField(null=True)),
                ('project_id', models.UUIDField(null=True)),
                ('private', models.BooleanField(default=False)),
                ('ai_assisted', models.BooleanField(default=False)),
                ('ip', models.GenericIPAddressField(null=True)),
                ('user_agent', models.CharField(blank=True, default='', max_length=255)),
                ('before', models.JSONField(encoder=django.core.serializers.json.DjangoJSONEncoder, null=True)),
                ('after', models.JSONField(encoder=django.core.serializers.json.DjangoJSONEncoder, null=True)),
                ('reason', models.TextField(blank=True, default='')),
            ],
            options={
                'db_table': 'pz_core_audit',
                'indexes': [models.Index(fields=['at'], name='pz_core_audit_at'), models.Index(fields=['actor_id', 'at'], name='pz_core_audit_actor'), models.Index(fields=['action', 'at'], name='pz_core_audit_action'), models.Index(fields=['target_type', 'target_id'], name='pz_core_audit_target')],
            },
        ),
        migrations.RunPython(
            lambda apps, schema_editor: apply_sql(schema_editor, "guard_g5"),
            lambda apps, schema_editor: revert_sql(schema_editor, "guard_g5"),
        ),
    ]
