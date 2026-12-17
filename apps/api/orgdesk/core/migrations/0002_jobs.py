import django.utils.timezone
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('od_core', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='Job',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('kind', models.CharField(max_length=64)),
                ('payload', models.JSONField(default=dict)),
                ('run_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('state', models.CharField(choices=[('queued', 'Queued'), ('running', 'Running'), ('done', 'Done'), ('failed', 'Failed')], default='queued', max_length=8)),
                ('started_at', models.DateTimeField(blank=True, null=True)),
                ('attempts', models.PositiveSmallIntegerField(default=0)),
                ('max_attempts', models.PositiveSmallIntegerField(default=6)),
                ('last_error', models.TextField(blank=True, default='')),
                ('dedupe_key', models.CharField(blank=True, max_length=255, null=True)),
                ('chain_id', models.UUIDField(blank=True, null=True)),
                ('depth', models.PositiveSmallIntegerField(default=0)),
                ('rule_id', models.UUIDField(blank=True, null=True)),
                ('private', models.BooleanField(default=False)),
            ],
            options={
                'db_table': 'od_core_job',
                'indexes': [models.Index(fields=['state', 'run_at'], name='od_core_job_due')],
                'constraints': [models.UniqueConstraint(condition=models.Q(('state', 'queued')), fields=('dedupe_key',), name='od_core_job_one_queued_per_key')],
            },
        ),
        migrations.CreateModel(
            name='TaskFailure',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('task_name', models.CharField(max_length=255)),
                ('task_id', models.CharField(max_length=64)),
                ('error', models.TextField(blank=True, default='')),
                ('failed_at', models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                'db_table': 'od_core_task_failure',
                'indexes': [models.Index(fields=['-failed_at'], name='od_core_task_failure_newest')],
            },
        ),
    ]
