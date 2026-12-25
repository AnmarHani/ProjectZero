# SPDX-License-Identifier: AGPL-3.0-only

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from projectzero.org.access import compare


class Command(BaseCommand):
    help = (
        "Compare what everybody can reach now with the snapshot: the one that the migration to the one rule took, or "
        "one taken with --take. Fails when anybody gained anything."
    )

    def add_arguments(self, parser):
        parser.add_argument("--take", action="store_true", help="Put what everybody can reach now in the snapshot.")

    def handle(self, **options):
        if options["take"]:
            with transaction.atomic():
                rows = compare.after()
                compare.store(rows)
            self.stdout.write(f"The snapshot has {len(rows)} rows now.")
            return
        before = compare.stored()
        if not before:
            raise CommandError("The snapshot is empty. Take one with --take first.")
        found = compare.differences(before, compare.after(), compare.below)
        if found.losses:
            self.stdout.write(f"{len(found.losses)} rows lost:\n{compare.told(found.losses)}")
        if found.gains:
            raise CommandError(f"{len(found.gains)} rows gained:\n{compare.told(found.gains)}")
        self.stdout.write(f"No row gained, of {len(before)} in the snapshot.")
