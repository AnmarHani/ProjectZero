# SPDX-License-Identifier: AGPL-3.0-only

"""The one that stands on what automations write. It is no person: nobody signs in with it, and it is in no list."""

from uuid import UUID

from django.contrib.auth.hashers import make_password

from projectzero.core import i18n
from plane.db.models import User

# The same everywhere, because the web app knows its name and picture. See `apps/web/projectzero/people/automation.ts`.
ID = UUID("00000000-0000-4000-8000-00006175746f")
EMAIL = "automation@projectzero.invalid"
PICTURE = "/automation.svg"


def account():
    """Made when it is needed first. It has no password, and Plane refuses every sign-in of a bot."""
    known = {"email": EMAIL, "username": ID.hex, "display_name": "Automation", "first_name": "Automation"}
    closed = {"avatar": PICTURE, "password": make_password(None), "is_password_autoset": True}
    return User.objects.get_or_create(id=ID, defaults={**known, **closed, "is_bot": True, "is_active": False})[0]


def called(user, locale=None):
    """The name that readers of this language see. Only this account has one in each."""
    return i18n.t("people.automation", locale) if user.id == ID else user.display_name


def names_of(ids, locale=None):
    """`{id: name}`, also of people who have left."""
    return {user.id: called(user, locale) for user in User.objects.filter(id__in=ids).only("id", "display_name")}
