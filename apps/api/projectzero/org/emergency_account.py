# SPDX-License-Identifier: AGPL-3.0-only

"""The one account of the admin console, for the day nobody can sign in to the app."""

import secrets
import uuid
from typing import NamedTuple

from django.contrib.auth.hashers import make_password
from django.db import transaction

from projectzero.core.errors import Conflict
from projectzero.org import totp
from plane.db.models import Profile, User
from plane.license.models import Instance, InstanceAdmin


class Way(NamedTuple):
    """What can be shown only now."""

    password: str
    address: str
    codes: list


def exists():
    return InstanceAdmin.objects.exclude(user=None).exists()


@transaction.atomic
def create(actor, email):
    """The account, with a password and a second factor. Refuses when there is one, or when the address is taken."""
    instance = Instance.objects.select_for_update().first()
    if exists():
        raise Conflict("account_exists", message_key="setup.account_exists")
    if User.objects.filter(email=email).exists():
        raise Conflict("has_account", {"email": email}, message_key="setup.has_account")
    password = secrets.token_urlsafe(18)
    user = User.objects.create(
        email=email,
        username=uuid.uuid4().hex,
        password=make_password(password),
        first_name="Emergency",
        last_name="account",
        display_name="Emergency account",
        # Nobody works with it. So it is in no list of people, gets no membership, and only the console lets it in.
        is_bot=True,
    )
    Profile.objects.create(user=user)
    InstanceAdmin.objects.create(instance=instance, user=user)
    instance.is_setup_done = True
    instance.save(update_fields=["is_setup_done"])
    return Way(password, *totp.enrol(user, actor))
