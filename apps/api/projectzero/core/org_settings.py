# SPDX-License-Identifier: AGPL-3.0-only

"""Language, time zone and currency of the whole organization, where its source code is offered, and what automations
may do."""

from django.db import transaction

from projectzero.core import audit, hooks, zones
from projectzero.core.models import OrgSettings
from plane.db.models import User, Workspace

KEYS = (
    "default_locale",
    "timezone",
    "currency",
    "source_url",
    "automation_scripts",
    "automation_web",
    "automation_email_outside",
)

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
            # Who never chose a time zone has the organization's, also after it moved.
            fixed = hooks.call("personal_timezones", default=())
            zones.move_people(User, before["timezone"], after["timezone"], fixed=fixed)
        audit.record("org.settings_changed", actor=actor, target_id=settings.id, before=before, after=after)
    return settings
