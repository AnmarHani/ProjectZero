# SPDX-License-Identifier: AGPL-3.0-only

"""Which day it is, and for whom (TK-405). A person's today is the day in their own time zone, so that "today" and
"late" mean the same on the server as in the lists they look at. A job that is about nobody goes by the organization's
time zone. A person who never chose a time zone has the organization's: new people get it when they first sign in
(`org.invitations`), people who were left on UTC got it once (migration `od_core` 0007), and when the organization
moves to another time zone, the people who were on the old one move with it."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone

from orgdesk.core.models import OrgSettings


def organization():
    """The organization's time zone."""
    return ZoneInfo(OrgSettings.get().timezone)


def of(user=None):
    """The person's time zone, or the organization's for nobody and for a name that is not a time zone."""
    name = getattr(user, "user_timezone", None)
    if name:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    return organization()


def today(user=None):
    """The day it is now for the person, or in the organization for nobody."""
    return timezone.localdate(timezone=of(user))


def move_people(user_model, old, new):
    """Give the time zone `new` to the people on `old`, which was the organization's. Whoever chose `old` on purpose
    cannot be told apart from whoever was given it, and can set it back on their profile. Returns how many moved.
    `user_model` is Plane's user, or its historical model in a migration."""
    if not old or not new or old == new:
        return 0
    return user_model.objects.filter(user_timezone=old, is_bot=False).update(user_timezone=new)
