# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.core.management.base import BaseCommand, CommandError

from projectzero.core.errors import Conflict, NotFound
from projectzero.org.access import ownership


class Command(BaseCommand):
    help = "Recover ownership for an existing active person. The previous Owner becomes an Admin."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *, email, **options):
        try:
            ownership.recover(email)
        except NotFound as error:
            raise CommandError("No active person has that email address.") from error
        except Conflict as error:
            raise CommandError("That person already owns the organization.") from error
        self.stdout.write("Ownership transferred.")
