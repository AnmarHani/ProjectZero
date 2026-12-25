# SPDX-License-Identifier: AGPL-3.0-only

import secrets

from django.core.management.base import BaseCommand, CommandError

from projectzero.core.i18n import LOCALES
from projectzero.sample import make, people


class Command(BaseCommand):
    help = "Fill an empty server with a made-up company, to look around in. It takes a few minutes."

    def add_arguments(self, parser):
        parser.add_argument("--language", choices=LOCALES, default="en")
        parser.add_argument("--password", help="for all of its people, otherwise one is made up and printed")

    def handle(self, *, language, password, **options):
        password = password or secrets.token_urlsafe(9)
        try:
            make.run(language, password, say=self.stdout.write)
        except make.NotEmpty as error:
            raise CommandError(
                "People have accounts on this server already. Only an empty one can be filled."
            ) from error
        self.stdout.write(
            f"Sign in as {people.OWNER}@{people.DOMAIN} (owner) or nour@{people.DOMAIN} (runs a project)."
        )
        self.stdout.write(f"The password of everybody is {password}")
