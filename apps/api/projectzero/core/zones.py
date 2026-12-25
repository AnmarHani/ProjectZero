# SPDX-License-Identifier: AGPL-3.0-only

"""Which day it is, and for whom. A person's today is the day in their own time zone, so that "today" and
"late" mean the same on the server as in the lists they look at. A job that is about nobody goes by the organization's
time zone. A person who never chose a time zone has the organization's: new people get it when they first sign in
(`org.invitations`), people who were left on UTC got it once (migration `pz_core` 0008), and when the organization
moves, people who still use the default move with it. Confirming a profile time zone makes it personal."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone

from projectzero.core.models import OrgSettings


def organization():
    """The organization's time zone."""
    return ZoneInfo(OrgSettings.get().timezone)


def of(user=None):
    """The person's time zone, or the organization's for nobody, for a name that is not a time zone and for an account
    that is no person."""
    name = None if getattr(user, "is_bot", False) else getattr(user, "user_timezone", None)
    if name:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    return organization()


def today(user=None):
    """The day it is now for the person, or in the organization for nobody."""
    return timezone.localdate(timezone=of(user))


def move_people(user_model, old, new, *, fixed=()):
    """Move people following the default. The historical UTC migration predates explicit profile choices."""
    if not old or not new or old == new:
        return 0
    following = user_model.objects.filter(user_timezone=old, is_bot=False).exclude(pk__in=fixed)
    return following.update(user_timezone=new)
