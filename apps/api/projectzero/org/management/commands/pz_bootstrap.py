# SPDX-License-Identifier: AGPL-3.0-only

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from projectzero.core.models import OrgSettings
from projectzero.org import changes, setup
from projectzero.org.access import ownership
from plane.db.models import Profile, User, Workspace


class Command(BaseCommand):
    help = "Create the organization's workspace and settings. Running it again changes nothing."

    def add_arguments(self, parser):
        parser.add_argument("--name", help="name of the organization, for a new workspace")
        parser.add_argument("--slug", help="its short name in addresses, for a new workspace")
        parser.add_argument("--org-admin", metavar="EMAIL", help="the first Owner of the organization")

    @transaction.atomic
    def handle(self, *, name, slug, org_admin, **options):
        workspaces = list(Workspace.objects.all()[:2])
        if len(workspaces) > 1:
            raise CommandError("There is more than one workspace. Keep one and delete the others first.")
        if not workspaces and not (name and slug):
            raise CommandError("There is no workspace yet. Give --name and --slug.")

        try:
            workspace, system = setup.found_workspace(name, slug)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        OrgSettings.get()

        if org_admin:
            with changes.change(system, "bootstrap") as ch:
                email = org_admin.strip().lower()
                if User.objects.filter(email=email).exclude(is_active=True, is_bot=False).exists():
                    raise CommandError(f"The account {email} is switched off, so it cannot be the Owner.")
                if ownership.current_id() is None:
                    person = setup.account(email)
                    Profile.objects.get_or_create(user=person)
                    ownership.initialize(ch, person)
            setup.finish()
        self.stdout.write(f"Workspace {workspace.name} ({workspace.slug}) is ready.")
