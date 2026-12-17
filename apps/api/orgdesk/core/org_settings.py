# SPDX-License-Identifier: AGPL-3.0-only

"""Language, time zone and currency of the whole organization, and where its source code is offered."""

from django.db import transaction

from orgdesk.core import audit
from orgdesk.core.models import OrgSettings
from plane.db.models import Workspace

KEYS = ("default_locale", "timezone", "currency", "source_url")

audit.register_action("org.settings_changed", "organization", keys=KEYS)


@transaction.atomic
def update(actor, values):
    settings = OrgSettings.objects.select_for_update().get(id=OrgSettings.get().id)
    before = {key: getattr(settings, key) for key in values if getattr(settings, key) != values[key]}
    if before:
        after = {key: values[key] for key in before}
        for key, value in after.items():
            setattr(settings, key, value)
        settings.save()
        if "timezone" in after:
            # Plane shows dates of cycles and exports in the time zone of its workspace.
            Workspace.objects.update(timezone=after["timezone"])
        audit.record("org.settings_changed", actor=actor, target_id=settings.id, before=before, after=after)
    return settings
