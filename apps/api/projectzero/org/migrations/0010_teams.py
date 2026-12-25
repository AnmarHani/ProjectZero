# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q


def _in_the_data(old, new):
    """The kind of an audience entry, and the key of an invitation. The log stays as it was written, and
    `projectzero.core.audit.read` knows both words."""

    def change(apps, schema_editor):
        apps.get_model("pz_org", "AudienceEntry").objects.filter(kind=old).update(kind=new)
        invitations = apps.get_model("pz_org", "Invitation").objects
        for invitation, preset in invitations.values_list("pk", "preset"):
            if f"{old}s" in preset:
                preset[f"{new}s"] = preset.pop(f"{old}s")
                invitations.filter(pk=invitation).update(preset=preset)

    return change


class Migration(migrations.Migration):
    """Groups become teams of the organization. Every row keeps its ID, and nobody leads one until somebody says so."""

    dependencies = [("pz_org", "0009_places")]
    operations = [
        migrations.RemoveConstraint("Group", "pz_org_group_has_a_name"),
        migrations.RemoveConstraint("GroupMember", "pz_org_group_member_once"),
        migrations.RemoveConstraint("AudienceEntry", "pz_org_audience_entry_matches_kind"),
        migrations.RemoveConstraint("AudienceEntry", "pz_org_audience_entry_once"),
        migrations.RenameModel("Group", "Team"),
        migrations.AlterModelTable("Team", "pz_org_team"),
        migrations.RenameModel("GroupMember", "TeamMember"),
        migrations.AlterModelTable("TeamMember", "pz_org_team_member"),
        migrations.RenameField("TeamMember", "group", "team"),
        migrations.RenameField("AudienceEntry", "group", "team"),
        migrations.AlterField(
            "AudienceEntry",
            "kind",
            models.CharField(
                choices=[
                    ("everyone", "Everyone"),
                    ("person", "Person"),
                    ("team", "Team"),
                    ("department", "Department"),
                ],
                max_length=10,
            ),
        ),
        migrations.RunPython(_in_the_data("group", "team"), _in_the_data("team", "group")),
        migrations.AddField(
            "Team",
            "department",
            models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="teams",
                to="pz_org.department",
            ),
        ),
        migrations.AddField("TeamMember", "is_lead", models.BooleanField(default=False)),
        migrations.AddConstraint(
            "Team", models.CheckConstraint(condition=~Q(name_en="", name_ar=""), name="pz_org_team_has_a_name")
        ),
        migrations.AddConstraint(
            "TeamMember", models.UniqueConstraint(fields=("team", "user"), name="pz_org_team_member_once")
        ),
        migrations.AddConstraint(
            "AudienceEntry",
            models.CheckConstraint(
                condition=Q(kind="everyone", user=None, team=None, department=None)
                | Q(kind="person", user__isnull=False, team=None, department=None)
                | Q(kind="team", user=None, team__isnull=False, department=None)
                | Q(kind="department", user=None, team=None, department__isnull=False),
                name="pz_org_audience_entry_matches_kind",
            ),
        ),
        migrations.AddConstraint(
            "AudienceEntry",
            models.UniqueConstraint(
                fields=("audience", "user", "team", "department"),
                name="pz_org_audience_entry_once",
                nulls_distinct=False,
            ),
        ),
    ]
