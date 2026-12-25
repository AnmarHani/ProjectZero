# SPDX-License-Identifier: AGPL-3.0-only

"""The first person of a new server.

While nobody has an account here, `pz_setup_code` prints a code in the log of the server, and whoever has it can found
the organization and become its Owner. Only a hash of the code is stored. Afterwards all of this answers "not found".

An organization where people work but that has lost its Owner is not new: `pz_transfer_owner` is the way for it.
"""

import hashlib
import secrets
import uuid
from datetime import timedelta
from math import ceil

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.text import slugify

from projectzero.core import audit, org_settings
from projectzero.core.errors import Conflict, NotFound, PzError, Refused
from projectzero.core.setup_models import SetupCode
from projectzero.org import changes, people
from projectzero.org.access import ownership
from plane.db.models import Profile, User, Workspace
from plane.license.models import Instance
from plane.utils.constants import RESTRICTED_WORKSPACE_SLUGS

# `.invalid` is reserved: no mail can reach it and no sign-in provider can vouch for it.
SYSTEM_EMAIL = "system@projectzero.invalid"

# Without 0, O, 1 and I, which look alike.
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
LENGTH, GROUP = 12, 4
# So many wrong tries, whoever they come from, lock the setup for everybody.
WRONG, LOCKED_FOR = 10, timedelta(minutes=15)

FOUNDED = "org.founded"
audit.register_action(FOUNDED, "organization")


def needed():
    return ownership.current_id() is None and not people.active().exists()


@transaction.atomic
def new_code():
    """A code that ends the one before it and its lock, or None if this server has people already."""
    changes.wait_for_others()
    if not needed():
        SetupCode.objects.all().delete()
        return None
    code = "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))
    SetupCode.objects.all().delete()
    SetupCode.objects.create(code_hash=_hash(code))
    return "-".join(code[i : i + GROUP] for i in range(0, LENGTH, GROUP))


def check(code):
    """Raise unless this is the code. A wrong one counts, also when nothing else was sent."""
    with transaction.atomic():
        refusal = _refusal(code)
    if refusal:
        raise refusal


def found(code, *, organization, first_name, last_name, email, password, language, timezone):
    """Make the organization and its Owner, all or nothing. Of several people who try at once, one succeeds."""
    with transaction.atomic():
        changes.wait_for_others()
        refusal = _refusal(code)
        if refusal is None:
            if User.objects.filter(email=email).exists():
                raise Conflict("has_account", {"email": email}, message_key="setup.has_account")
            workspace, _ = found_workspace(organization, _slug(organization))
            Workspace.objects.filter(id=workspace.id).update(name=organization)
            name = f"{first_name} {last_name}".strip()
            person = User.objects.create(
                email=email,
                username=uuid.uuid4().hex,
                password=make_password(password),
                first_name=first_name,
                last_name=last_name,
                display_name=name,
                user_timezone=timezone,
            )
            Profile.objects.create(user=person, language=language, is_onboarded=True, last_workspace_id=workspace.id)
            org_settings.update(person, {"default_locale": language, "timezone": timezone})
            with changes.change(person, "setup") as ch:
                ownership.initialize(ch, person)
                ch.audit(FOUNDED, target_id=workspace.id)
            finish(organization)
    if refusal:
        raise refusal
    return person, workspace


def finish(organization=None):
    """The organization has its Owner: nobody is asked for a code again, and Plane's own first page is over."""
    SetupCode.objects.all().delete()
    Instance.objects.update(is_setup_done=True, **({"instance_name": organization} if organization else {}))


def account(email, **values):
    values = {"username": uuid.uuid4().hex, "password": make_password(None), "is_password_autoset": True, **values}
    return User.objects.get_or_create(email=email.strip().lower(), defaults=values)[0]


def found_workspace(name, slug):
    """The one workspace and the system account that owns it. Makes what is missing and may raise `ValidationError`."""
    system = account(SYSTEM_EMAIL, display_name="System", first_name="System", is_bot=True, is_active=False)
    workspace = Workspace.objects.first() or Workspace(name=name, slug=slug)
    # Deleting the owner would delete the workspace, so the owner is never a person.
    if workspace.owner_id != system.id:
        workspace.owner = system
        workspace.full_clean(exclude=["logo_asset", "created_by", "updated_by"])
        workspace.save()
    return workspace, system


def _refusal(code):
    """What speaks against this code, or None. The row is locked, so tries that come together are counted one by one."""
    row = SetupCode.objects.select_for_update().first()
    if not needed():
        return NotFound()
    now = timezone.now()
    if row and row.locked_until and row.locked_until > now:
        minutes = ceil((row.locked_until - now).total_seconds() / 60)
        return PzError("setup_locked", 429, {"minutes": minutes}, message_key="setup.locked")
    if row and constant_time_compare(_hash(code), row.code_hash):
        return None
    if row:
        row.wrong += 1
        if row.wrong >= WRONG:
            row.wrong, row.locked_until = 0, now + LOCKED_FOR
        row.save()
    return Refused("setup_code_wrong", message_key="setup.code_wrong")


def _hash(code):
    """The code is random and long, so a slow hash would add nothing."""
    return hashlib.sha256("".join(str(code or "").upper().replace("-", " ").split()).encode()).hexdigest()


def _slug(name):
    """The short name in addresses. An Arabic name has no letters for it, and some words are addresses already."""
    slug = slugify(name)[:48].strip("-_")
    return slug if slug and slug not in {*RESTRICTED_WORKSPACE_SLUGS, "help", "join", "connect"} else "organization"
