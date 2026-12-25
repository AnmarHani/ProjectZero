# SPDX-License-Identifier: AGPL-3.0-only

from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from projectzero.org.models import Department
from projectzero.req.service import purge


class Command(BaseCommand):
    help = (
        "Delete for good the closed requests of a department that ended before a day, with their files, comments and "
        "notices. Open requests and drafts stay. The audit log records how many."
    )

    def add_arguments(self, parser):
        parser.add_argument("--department", required=True, help="the code of the department, as IT in IT-142")
        parser.add_argument(
            "--before", required=True, type=date.fromisoformat, help="a day such as 2025-01-31, which itself stays"
        )
        parser.add_argument("--yes", action="store_true", help="delete without asking first")

    def handle(self, *, department, before, yes, **options):
        found = Department.objects.filter(code=department.upper()).first()
        if found is None:
            raise CommandError("No department has that code.")
        count = purge.ended(found.id, before).count()
        if not count:
            self.stdout.write(f"No closed request of {found.code} ended before that day. Nothing was deleted.")
            return
        question = f"Delete {count} closed request(s) of {found.code} for good? This cannot be undone. Type yes: "
        if not yes and input(question).strip().lower() != "yes":
            self.stdout.write("Nothing was deleted.")
            return
        with transaction.atomic():
            count = purge.delete_ended(found, before, None)
        self.stdout.write(f"Deleted {count} request(s) for good. The audit log has the count.")
