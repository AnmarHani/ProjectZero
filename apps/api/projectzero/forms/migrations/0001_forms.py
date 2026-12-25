# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

import projectzero.forms.form_models


def _id():
    return ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False))


def _id_and_times():
    return [
        _id(),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
    ]


def _maybe(to):
    return models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=to)


def _part_of(to, related_name="+", **more):
    return models.ForeignKey(
        on_delete=django.db.models.deletion.CASCADE, related_name=related_name, to=to, **more
    )


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("db", "0125_reset_project_deploy_board_identity"),
        ("pz_org", "0010_teams"),
    ]
    operations = [
        migrations.CreateModel(
            name="Form",
            fields=[
                *_id_and_times(),
                ("name", models.CharField(blank=True, default="", max_length=300)),
                ("owner", _maybe(settings.AUTH_USER_MODEL)),
                ("edit_audience", _maybe("pz_org.audience")),
                ("read_audience", _maybe("pz_org.audience")),
                ("audience", _maybe("pz_org.audience")),
                ("invited", _maybe("pz_org.audience")),
                ("settings", models.JSONField(default=dict)),
                ("draft", models.JSONField(default=dict)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("key", models.CharField(default=projectzero.forms.form_models.new_key, max_length=43, unique=True)),
                (
                    "state",
                    models.CharField(
                        choices=[("draft", "Draft"), ("open", "Open"), ("closed", "Closed")],
                        default="draft",
                        max_length=6,
                    ),
                ),
                ("results_shown", models.BooleanField(default=False)),
                ("reminded_at", models.DateTimeField(null=True)),
                ("told_on", models.DateField(null=True)),
            ],
            options={"db_table": "pz_form_form"},
        ),
        migrations.CreateModel(
            name="Version",
            fields=[
                *_id_and_times(),
                ("form", _part_of("pz_forms.form", "versions")),
                ("number", models.PositiveIntegerField()),
                ("definition", models.JSONField()),
            ],
            options={
                "db_table": "pz_form_version",
                "constraints": [
                    models.UniqueConstraint(fields=("form", "number"), name="pz_form_version_number_once")
                ],
            },
        ),
        migrations.AddField(model_name="form", name="live", field=_maybe("pz_forms.version")),
        migrations.CreateModel(
            name="Answer",
            fields=[
                _id(),
                ("form", _part_of("pz_forms.form", "answers")),
                ("version", _part_of("pz_forms.version")),
                ("person", _maybe(settings.AUTH_USER_MODEL)),
                ("anonymous", models.BooleanField(default=False)),
                ("values", models.JSONField(default=dict)),
                ("score", models.PositiveIntegerField(null=True)),
                ("day", models.DateField()),
                ("sent_at", models.DateTimeField(null=True)),
                ("changed_at", models.DateTimeField(null=True)),
                ("seconds", models.PositiveIntegerField(null=True)),
                ("held", models.BooleanField(default=False)),
            ],
            options={
                "db_table": "pz_form_answer",
                "indexes": [
                    models.Index(fields=["form", "day"], name="pz_form_answer_day"),
                    models.Index(fields=["form", "person"], name="pz_form_answer_person"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(anonymous=False)
                        | Q(anonymous=True, person=None, sent_at=None, changed_at=None, seconds=None),
                        name="pz_form_answer_anonymous",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="Answered",
            fields=[
                (
                    "form",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="+",
                        serialize=False,
                        to="pz_forms.form",
                    ),
                ),
                ("people", models.JSONField(default=list)),
            ],
            options={"db_table": "pz_form_answered"},
        ),
        migrations.CreateModel(
            name="AnswerFile",
            fields=[
                *_id_and_times(),
                ("form", _part_of("pz_forms.form", "files")),
                ("question", models.CharField(max_length=24)),
                ("person", _maybe(settings.AUTH_USER_MODEL)),
                ("answer", _part_of("pz_forms.answer", "files", null=True)),
                ("asset", _part_of("db.fileasset")),
                ("name", models.CharField(max_length=255)),
            ],
            options={"db_table": "pz_form_answer_file"},
        ),
        migrations.CreateModel(
            name="Picture",
            fields=[
                *_id_and_times(),
                ("form", _part_of("pz_forms.form", "pictures")),
                ("asset", _part_of("db.fileasset")),
            ],
            options={"db_table": "pz_form_picture"},
        ),
        migrations.CreateModel(
            name="OrgForms",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=projectzero.forms.form_models.ORG_FORMS_ID,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("public_forms", models.BooleanField(default=True)),
            ],
            options={
                "db_table": "pz_form_org",
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(id=projectzero.forms.form_models.ORG_FORMS_ID), name="pz_form_org_one_row"
                    )
                ],
            },
        ),
    ]
