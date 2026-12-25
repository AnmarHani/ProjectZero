# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations


class Migration(migrations.Migration):
    """A role has no kind of place any more. `pz_req`'s migration `one_rule` emptied the column."""

    dependencies = [("pz_org", "0013_one_rule_tables"), ("pz_req", "0007_one_rule")]
    operations = [migrations.RemoveField("Role", "place_type")]
