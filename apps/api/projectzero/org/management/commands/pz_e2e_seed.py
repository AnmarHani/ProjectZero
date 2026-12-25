# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A fresh, isolated workspace for the browser acceptance tests."""

import os

from crum import impersonate
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from projectzero.ai.connection_models import AICapabilityAssignment, AIConnection
from projectzero.org import audience, changes, departments, grants, projects, roles, teams
from projectzero.org.access import ownership
from plane.db.models import Issue, Profile, State, Sticky, User, Workspace, WorkspaceUserProperties
from plane.license.models import Instance, InstanceConfiguration

PASSWORD = "Sample-Cedar-074!"
ROLES = ("admin", "department", "manager", "member", "viewer")


class Command(BaseCommand):
    help = "Seed the disposable ProjectZero browser test database."

    def handle(self, **options):
        db = connection.settings_dict
        if os.getenv("PZ_E2E") != "1" or db["NAME"] != "projectzero_e2e" or db["HOST"] != "e2e-db":
            raise CommandError("Run the seed only in the disposable projectzero-e2e stack with PZ_E2E=1.")
        self.seed()

    @transaction.atomic
    def seed(self):
        if Workspace.objects.exists() or User.objects.filter(is_bot=False).exists():
            raise CommandError("The database already contains users or workspaces. Start a fresh test stack.")

        call_command("pz_bootstrap", name="Cedar office", slug="cedar")
        workspace = Workspace.objects.get()
        Instance.objects.create(
            instance_name="Cedar",
            instance_id="cedar-e2e",
            current_version="1",
            last_checked_at=timezone.now(),
            is_setup_done=True,
            is_telemetry_enabled=False,
        )
        for key, value in {
            "ENABLE_EMAIL_PASSWORD": "1",
            "IS_GOOGLE_ENABLED": "0",
            "LLM_ENABLED": "1",
            "LLM_BASE_URL": "http://fake-ai:8001",
            "LLM_MODEL": "plain",
        }.items():
            InstanceConfiguration.objects.update_or_create(
                key=key, defaults={"value": value, "category": "AI" if key.startswith("LLM_") else "AUTHENTICATION"}
            )

        for capability, model in (("chat", "cedar"), ("text", "plain"), ("dashboards", "dashboard-draft")):
            address = "http://fake-ai:8001"
            server = AIConnection.objects.create(
                name=f"Cedar {capability}",
                base_url=address,
                model=model,
                last_test_report={"address": address, "model": model, "schema_ok": True},
            )
            AICapabilityAssignment.objects.update_or_create(
                capability=capability, defaults={"connection": server, "allow_agentic": capability == "chat"}
            )

        people = {}
        for locale in ("en", "ar"):
            for role in ROLES:
                name = f"{role.title()} {locale.upper()}"
                user = User.objects.create_user(
                    username=f"{role}-{locale}",
                    email=f"{role}-{locale}@e2e.example.com",
                    password=PASSWORD,
                    is_email_verified=True,
                    display_name=name,
                    first_name=name,
                )
                Profile.objects.update_or_create(
                    user=user, defaults={"language": locale, "is_onboarded": True, "last_workspace_id": workspace.id}
                )
                WorkspaceUserProperties.objects.get_or_create(workspace=workspace, user=user)
                people[role, locale] = user
            Sticky.objects.create(
                owner=people["manager", locale],
                workspace=workspace,
                description_html=(
                    '<p>Book van</p><ul data-type="taskList">'
                    '<li data-type="taskItem" data-checked="true"><p>Call print shop</p></li>'
                    '<li data-type="taskItem" data-checked="false"><p>Draft agenda</p></li></ul>'
                ),
            )
            for text in (
                "Renew the domain",
                "Send the price list to Omar",
                "Book the van for Thursday",
                "Banner sizes for the fair - ask Lina",
                "Call the print shop about the late boxes",
            ):
                Sticky.objects.create(
                    owner=people["member", locale], workspace=workspace, description_html=f"<p>{text}</p>"
                )

        def give(ch, person, role, place):
            target = audience.make([{"kind": "person", "id": person.id}])
            grants.give(ch, roles.builtin(role), target, place)

        admin = people["admin", "en"]
        with changes.change(workspace.owner, "Bootstrap test accounts") as ch:
            ownership.initialize(ch, admin)
            give(ch, people["admin", "ar"], "admin", {"organization": True})

        with changes.change(admin, "Browser test fixture") as ch:
            department = departments.create(ch, code="OPS", name_en="Operations", name_ar="العمليات")
            teams.create(ch, name_en="Cedar team", name_ar="فريق الأرز")

        lead = people["manager", "en"]
        with impersonate(lead), changes.change(lead, "Browser test projects") as ch:
            project = projects.create(
                ch, workspace, {"name": "Orchard", "identifier": "ORC", "issue_views_view": True}, kind="project"
            )
            private = projects.create(ch, workspace, {"name": "Nursery", "identifier": "NUR"}, kind="project")

        with changes.change(admin, "Browser test roles") as ch:
            for locale in ("en", "ar"):
                give(ch, people["department", locale], "manager", {"department": department.pk})
                for person, key in (("member", "editor"), ("viewer", "reader")):
                    give(ch, people[person, locale], key, {"project": project.pk})
            for item in (project, private):
                give(ch, people["manager", "ar"], "manager", {"project": item.pk})

        # A stable list for the work item and counts checks. Each emergency test creates its own item.
        state = State.objects.filter(project=project, group="unstarted").first()
        started = State.objects.filter(project=project, group="started").first()
        with impersonate(lead):
            for n in range(1, 5):
                Issue.objects.create(name=f"Seed inventory {n}", project=project, state=state if n < 4 else started)
        self.stdout.write("Cedar office is ready.")
