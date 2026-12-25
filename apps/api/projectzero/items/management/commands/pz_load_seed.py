# SPDX-License-Identifier: AGPL-3.0-only

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from projectzero.items import load_seed

register_extra = load_seed.register_extra


class Command(BaseCommand):
    help = "Create synthetic data in a disposable load database, or remove it."

    def add_arguments(self, parser):
        size = load_seed.Size()
        parser.add_argument("--people", type=int, default=size.people)
        parser.add_argument("--projects", type=int, default=size.projects)
        parser.add_argument("--items", type=int, default=size.items)
        parser.add_argument("--dashboard", action="store_true", help="add the dashboard replay fixture")
        parser.add_argument(
            "--sessions",
            metavar="FILE",
            help="sign in some of the people and write what the load test needs to this file, which only you can read",
        )
        parser.add_argument("--signed-in", type=int, default=50, help="how many people to sign in for --sessions")
        parser.add_argument("--remove", action="store_true", help="take out everything that the seed made")
        parser.add_argument(
            "--yes", "--force", action="store_true", help="run with the disposable database checks enabled"
        )

    def handle(self, *, people, projects, items, sessions, signed_in, remove, yes, dashboard, **options):
        if remove:
            if not yes:
                self.stdout.write("This would take out every person, project and field that the load seed made.")
                self.stdout.write("Run it with --remove --yes to take them out.")
                return
            try:
                load_seed.remove(out=self.stdout.write)
            except load_seed.Refused as refused:
                raise CommandError(str(refused)) from refused
            return
        size = load_seed.Size(people=people, projects=projects, items=items)
        if not yes:
            self.stdout.write(f"This would make {load_seed.what(size)}.")
            if dashboard:
                self.stdout.write("Add five departments, synthetic requests and a shared dashboard of twelve cards.")
            self.stdout.write("Use --yes in the disposable load database. Use --remove --yes to remove the seed.")
            return
        if sessions and (Path(sessions).exists() or Path(sessions).is_symlink()):
            raise CommandError("Choose a new file for the load sessions.")
        available = people - load_seed.DASHBOARD_VIEWERS if dashboard else people
        if sessions and (signed_in < 1 or signed_in > available):
            raise CommandError(f"Choose a background session count between 1 and {available}.")
        try:
            result = load_seed.make(size, out=self.stdout.write, dashboard=dashboard)
        except load_seed.Refused as refused:
            raise CommandError(str(refused)) from refused
        if sessions:
            plan = load_seed.sessions(result, signed_in, sessions)
            self.stdout.write(
                f"Signed in {len(plan['sessions'])} people for two days. The session file is {sessions}. Please "
                "delete the file after the test."
            )
