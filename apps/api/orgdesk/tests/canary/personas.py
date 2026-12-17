# SPDX-License-Identifier: AGPL-3.0-only

from django.conf import settings
from django.test import Client
from django.utils import timezone

from orgdesk.tests.canary.fixture import employee
from orgdesk.tests.give import ORG, give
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


# TK-033: switch to grants
def _in_project_a(canary, name, role, **kw):
    user = employee(canary, name)
    ProjectMember.objects.create(project=canary.project_a, member=user, role=role, **kw)
    return user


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
    return sign_in(_in_project_a(canary, "viewer", 5))


@persona
def removed_from_project(canary):
    return sign_in(_in_project_a(canary, "removed_from_project", 15, is_active=False))


@persona
def soft_deleted_member(canary):
    """Plane marks the membership as deleted and leaves it active. Our projector never does."""
    return sign_in(_in_project_a(canary, "soft_deleted_member", 15, deleted_at=timezone.now()))


@persona
def deactivated_person(canary):
    """Signed in before the account was switched off, and still a member on paper."""
    user = _in_project_a(canary, "deactivated_person", 15)
    client = sign_in(user)
    user.is_active = False
    user.save()
    return client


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
