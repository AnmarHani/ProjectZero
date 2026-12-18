# SPDX-License-Identifier: AGPL-3.0-only

from django.core.management.base import BaseCommand, CommandError

from orgdesk.items import meeting_forget


class Command(BaseCommand):
    help = (
        "Remove one email address, with its name and answers, from the participants of every Meeting (FR-33.29). "
        "The audit log records how many Meetings changed, not the address."
    )

    def add_arguments(self, parser):
        parser.add_argument("email", help="the participant's email address; the case of its letters does not matter")
        parser.add_argument("--dry-run", action="store_true", help="only say how many Meetings name the address")

    def handle(self, *, email, dry_run, **options):
        try:
            if dry_run:
                found = meeting_forget.holding(email).count()
                self.stdout.write(f"{found} Meeting(s) name this address. Nothing was changed.")
                return
            result = meeting_forget.forget(email)
        except ValueError as wrong:
            raise CommandError("That is not an email address.") from wrong
        self.stdout.write(f"Removed the address from {result['meetings']} Meeting(s). The audit log has the count.")
        if result["still_in_calendly"]:
            self.stdout.write(
                f"{result['still_in_calendly']} of them still follow Calendly, which keeps the person. Remove them "
                "from the booking in Calendly too, or a later change there brings them back."
            )
