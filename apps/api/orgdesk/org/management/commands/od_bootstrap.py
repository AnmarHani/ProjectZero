# SPDX-License-Identifier: AGPL-3.0-only

import uuid

from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from orgdesk.core.models import OrgSettings
from orgdesk.core.permissions import ORGANIZATION
from orgdesk.org import audience, changes, grants, people, roles
from plane.db.models import Profile, User, Workspace

# `.invalid` is reserved: no mail can reach it and no sign-in provider can vouch for it.
SYSTEM_EMAIL = "system@orgdesk.invalid"


def _account(email, **values):
    values = {"username": uuid.uuid4().hex, "password": make_password(None), "is_password_autoset": True, **values}
    return User.objects.get_or_create(email=email.strip().lower(), defaults=values)[0]


class Command(BaseCommand):
    help = "Create the organization's workspace and settings. Running it again changes nothing."

    def add_arguments(self, parser):
        parser.add_argument("--name", help="name of the organization, for a new workspace")
        parser.add_argument("--slug", help="its short name in addresses, for a new workspace")
        parser.add_argument("--org-admin", metavar="EMAIL", help="the first org admin")

    @transaction.atomic
    def handle(self, *, name, slug, org_admin, **options):
        workspaces = list(Workspace.objects.all()[:2])
        if len(workspaces) > 1:
            raise CommandError("There is more than one workspace. Keep one and delete the others first.")
        if not workspaces and not (name and slug):
            raise CommandError("There is no workspace yet. Give --name and --slug.")

        system = _account(SYSTEM_EMAIL, display_name="System", first_name="System", is_bot=True, is_active=False)
        workspace = workspaces[0] if workspaces else Workspace(name=name, slug=slug)
        # Deleting the owner would delete the workspace, so the owner is never a person.
        if workspace.owner_id != system.id:
            workspace.owner = system
            try:
                workspace.full_clean(exclude=["logo_asset", "created_by", "updated_by"])
            except ValidationError as error:
                raise CommandError(" ".join(error.messages)) from error
            workspace.save()
        OrgSettings.get()

        if org_admin:
            person = _account(org_admin)
            if not people.active().contains(person):
                raise CommandError(f"The account {person.email} is switched off, so it cannot be an org admin.")
            Profile.objects.get_or_create(user=person)
            with changes.change(system, "bootstrap") as ch:
                only_them = audience.make([{"kind": "person", "id": person.id}])
                grants.give(ch, roles.builtin("org_admin"), only_them, {ORGANIZATION: True})
        self.stdout.write(f"Workspace {workspace.name} ({workspace.slug}) is ready.")
