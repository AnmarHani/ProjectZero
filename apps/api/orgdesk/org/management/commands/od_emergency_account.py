# SPDX-License-Identifier: AGPL-3.0-only

import secrets
import uuid

from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction

from orgdesk.org import totp
from plane.db.models import Profile, User
from plane.license.models import Instance, InstanceAdmin


class Command(BaseCommand):
    help = (
        "Give the one account of the admin console a new second factor, or create this account. "
        "Prints the address for an authenticator app and ten recovery codes. They are shown only now."
    )

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)

    @transaction.atomic
    def handle(self, *, email, **options):
        email = email.strip().lower()
        # Plane's own setup page locks the row too, before it creates the first admin.
        instance = Instance.objects.select_for_update().first()
        if instance is None:
            raise CommandError("The server has not been started yet. Start it once, and then run this again.")
        admins = [admin.user for admin in InstanceAdmin.objects.exclude(user=None).select_related("user")]
        others = sorted(user.email for user in admins if user.email != email)
        if others:
            raise CommandError(f"The console already has an account, {', '.join(others)}. There can be only one.")

        password = None
        if admins:
            [user] = admins
            if not user.is_active:
                raise CommandError(f"The account {email} is switched off.")
        elif User.objects.filter(email=email).exists():
            raise CommandError(f"{email} belongs to somebody who works here. Give an address that has no account.")
        else:
            user, password = self._create(email, instance)
        address, codes = totp.enrol(user)

        if password:
            self.stdout.write(f"Created the account {email}.\nPassword: {password}\n")
        self.stdout.write(
            f"From now on the console asks {email} for a code.\n\n"
            f"Add this address to an authenticator app, or show it as a QR code:\n{address}\n\n"
            "Each of these recovery codes works once in place of a code. Keep them in a safe place:"
        )
        for code in codes:
            self.stdout.write(code)

    def _create(self, email, instance):
        try:
            validate_email(email)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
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
        return user, password
