# SPDX-License-Identifier: AGPL-3.0-only

from django.core.management.base import BaseCommand, CommandError

from orgdesk.items import load_seed


class Command(BaseCommand):
    help = (
        "Fill this server with made-up people, projects and work items for the load test, or take them out again. "
        "Meant for a copy of the server, not for the one people work on."
    )

    def add_arguments(self, parser):
        size = load_seed.Size()
        parser.add_argument("--people", type=int, default=size.people)
        parser.add_argument("--projects", type=int, default=size.projects)
        parser.add_argument("--items", type=int, default=size.items)
        parser.add_argument(
            "--sessions",
            metavar="FILE",
            help="sign in some of the people and write what the load test needs to this file, which only you can read",
        )
        parser.add_argument("--signed-in", type=int, default=50, help="how many people to sign in for --sessions")
        parser.add_argument("--remove", action="store_true", help="take out everything that the seed made")
        parser.add_argument("--yes", action="store_true", help="do it; without this, only say what would be done")

    def handle(self, *, people, projects, items, sessions, signed_in, remove, yes, **options):
        if remove:
            if not yes:
                self.stdout.write("This would take out every person, project and field that the load seed made.")
                self.stdout.write("Run it with --remove --yes to take them out.")
                return
            load_seed.remove(out=self.stdout.write)
            return
        size = load_seed.Size(people=people, projects=projects, items=items)
        if not yes:
            self.stdout.write(f"This would make {load_seed.what(size)}.")
            self.stdout.write("Run it on a copy of the server, with --yes. --remove --yes takes it all out again.")
            return
        try:
            result = load_seed.make(size, out=self.stdout.write)
        except load_seed.Refused as refused:
            raise CommandError(str(refused)) from refused
        if sessions:
            plan = load_seed.sessions(result, signed_in, sessions)
            self.stdout.write(
                f"Signed in {len(plan['sessions'])} people for two days. What the load test needs is in {sessions}; "
                "delete the file after the test."
            )
