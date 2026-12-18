# SPDX-License-Identifier: AGPL-3.0-only

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q

# What everybody could reach under the old rule, written by `od_req`'s migration `one_rule` and kept as the record of
# what it compared. No model reads it.
SNAPSHOT = """
CREATE TABLE od_org_access_snapshot (
    user_id uuid NOT NULL,
    kind varchar(16) NOT NULL,
    target_id varchar(80) NOT NULL,
    level varchar(64)
);
CREATE INDEX od_org_access_snapshot_user ON od_org_access_snapshot (user_id, kind);
"""

NEW_PLACES = (
    Q(place_type="organization", department=None, folder=None, project=None, type=None)
    | Q(place_type="department", department__isnull=False, folder=None, project=None, type=None)
    | Q(place_type="folder", department=None, folder__isnull=False, project=None, type=None)
    | Q(place_type="project", department=None, folder=None, project__isnull=False, type=None)
    | Q(place_type="type", department=None, folder=None, project=None, type__isnull=False)
)


class Migration(migrations.Migration):
    """What the one rule needs before its data can be converted (design 6.8): grants on folders and types, roles that
    may be without a kind of place, and the table of the snapshot."""

    dependencies = [("od_org", "0012_team_joins"), ("od_req", "0006_teams")]
    operations = [
        migrations.RemoveConstraint("Grant", "od_org_grant_matches_place_type"),
        migrations.AddField(
            "Grant",
            "folder",
            models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.CASCADE, related_name="grants", to="od_org.folder"
            ),
        ),
        migrations.AddField(
            "Grant",
            "type",
            models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.CASCADE, related_name="+", to="od_req.requesttype"
            ),
        ),
        migrations.AddConstraint(
            "Grant", models.CheckConstraint(condition=NEW_PLACES, name="od_org_grant_matches_place_type")
        ),
        migrations.RemoveConstraint("Role", "od_org_role_tier_matches_place"),
        migrations.AlterField("Role", "place_type", models.CharField(max_length=12, null=True)),
        migrations.AddConstraint(
            "Role",
            models.CheckConstraint(condition=Q(tier=None) | Q(tier__in=(5, 15, 20)), name="od_org_role_tier_is_a_level"),
        ),
        migrations.RunSQL(SNAPSHOT, "DROP TABLE od_org_access_snapshot"),
    ]
