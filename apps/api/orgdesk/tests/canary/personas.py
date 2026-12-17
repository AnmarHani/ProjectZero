# SPDX-License-Identifier: AGPL-3.0-only

from django.conf import settings
from django.test import Client
from django.utils import timezone

from orgdesk.org import changes, departments, projector
from orgdesk.tests.canary.fixture import employee
from orgdesk.tests.give import ORG, give, take
from plane.db.models import ProjectMember
from plane.license.models import Instance, InstanceAdmin

# Name -> function that takes the canary and returns a client signed in as that person.
PERSONAS = {}


def persona(function):
    """Add a kind of person to the sweep, under the name of the function."""
    PERSONAS[function.__name__] = function
    return function


def sign_in(user):
    client = Client(raise_request_exception=False)
    client.force_login(user)
    return client


def _in_project_a(canary, name, role):
    user = employee(canary, name)
    return user, give(user, role, {"project": canary.project_a.id})


@persona
def anonymous(canary):
    return Client(raise_request_exception=False)


@persona
def unrelated_employee(canary):
    return sign_in(employee(canary, "unrelated_employee"))


@persona
def member(canary):
    """The author of everything in project A."""
    return sign_in(canary.people["member"])


@persona
def member_of_another_project(canary):
    """The author of everything in project B."""
    return sign_in(canary.people["member_of_another_project"])


@persona
def viewer(canary):
    user, _ = _in_project_a(canary, "viewer", "viewer")
    return sign_in(user)


@persona
def member_of_both_projects(canary):
    """Sees both ends of the relations between them."""
    user, _ = _in_project_a(canary, "member_of_both_projects", "member")
    give(user, "member", {"project": canary.project_b.id})
    return sign_in(user)


@persona
def removed_from_project(canary):
    user, grant = _in_project_a(canary, "removed_from_project", "project_manager")
    take(grant)
    return sign_in(user)


@persona
def soft_deleted_member(canary):
    """Plane marks a membership as deleted and leaves it active. The projector switches it off within a minute."""
    user = employee(canary, "soft_deleted_member")
    ProjectMember.objects.create(project=canary.project_a, member=user, role=15, deleted_at=timezone.now())
    projector.reconcile()
    return sign_in(user)


@persona
def deactivated_person(canary):
    """Signed in before the account was switched off, and the projector has not run since."""
    user, _ = _in_project_a(canary, "deactivated_person", "member")
    client = sign_in(user)
    user.is_active = False
    user.save()
    return client


@persona
def department_manager(canary):
    """Runs the department with the queue and is the author of everything in it."""
    return sign_in(canary.people["department_manager"])


@persona
def department_member_not_resolver(canary):
    user = employee(canary, "department_member_not_resolver")
    with changes.change(user, "canary") as ch:
        departments.add_member(ch, canary.department, user)
    return sign_in(user)


@persona
def org_admin_no_other_grant(canary):
    """Runs the organization and reads nothing inside its projects."""
    user = employee(canary, "org_admin_no_other_grant")
    give(user, "org_admin", ORG)
    return sign_in(user)


@persona
def console_admin(canary):
    """The emergency account: runs the installation and is in no project."""
    user = employee(canary, "console_admin")
    InstanceAdmin.objects.create(instance=Instance.objects.get(), user=user, role=20)
    client = sign_in(user)
    client.cookies[settings.ADMIN_SESSION_COOKIE_NAME] = client.cookies[settings.SESSION_COOKIE_NAME].value
    return client
