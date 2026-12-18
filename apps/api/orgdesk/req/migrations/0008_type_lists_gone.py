# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations


class Migration(migrations.Migration):
    """Who may send to a type, read its requests and resolve them is said by roles on it now (design 6.8, step 5)."""

    dependencies = [("od_req", "0007_one_rule"), ("od_org", "0014_role_place_type_gone")]
    operations = [
        migrations.RemoveField("RequestType", "requester_audience"),
        migrations.RemoveField("RequestType", "resolver_audience"),
        migrations.RemoveField("RequestType", "viewer_audience"),
    ]
