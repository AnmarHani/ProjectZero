# SPDX-License-Identifier: AGPL-3.0-only

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction

from projectzero.org import emergency_account, totp
from plane.db.models import User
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
        # Locked, so that two runs at once cannot make two accounts.
        if Instance.objects.select_for_update().first() is None:
            raise CommandError("The server has not been started yet. Start it once, and then run this again.")
        admins = [admin.user for admin in InstanceAdmin.objects.exclude(user=None).select_related("user")]
        others = sorted(user.email for user in admins if user.email != email)
        if others:
            raise CommandError(f"The console already has an account, {', '.join(others)}. There can be only one.")

        if admins:
            [user] = admins
            if not user.is_active:
                raise CommandError(f"The account {email} is switched off.")
            password, (address, codes) = None, totp.enrol(user)
        elif User.objects.filter(email=email).exists():
            raise CommandError(f"{email} belongs to somebody who works here. Give an address that has no account.")
        else:
            try:
                validate_email(email)
            except ValidationError as error:
                raise CommandError(" ".join(error.messages)) from error
            password, address, codes = emergency_account.create(None, email)

        if password:
            self.stdout.write(f"Created the account {email}.\nPassword: {password}\n")
        self.stdout.write(
            f"From now on the console asks {email} for a code.\n\n"
            f"Add this address to an authenticator app, or show it as a QR code:\n{address}\n\n"
            "Each of these recovery codes works once in place of a code. Keep them in a safe place:"
        )
        for code in codes:
            self.stdout.write(code)
