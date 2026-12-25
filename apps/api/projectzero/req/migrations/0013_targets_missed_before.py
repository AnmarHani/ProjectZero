# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations
from django.db.models import F
from django.utils import timezone


def missed(apps, schema_editor):
    """Nobody was told of a near or missed target before. From now on people are, but not of all the old ones at once."""
    now = timezone.now()
    running = apps.get_model("pz_req", "Target").objects.filter(completed_at=None)
    running.filter(breached_at=None, due_at__lt=now).update(breached_at=F("due_at"))
    running.filter(warned_at=None, warn_at__lte=now).update(warned_at=now)


class Migration(migrations.Migration):
    dependencies = [("pz_req", "0012_deletion")]
    operations = [migrations.RunPython(missed, migrations.RunPython.noop, elidable=True)]
