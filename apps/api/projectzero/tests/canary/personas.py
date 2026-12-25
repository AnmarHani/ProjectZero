# SPDX-License-Identifier: AGPL-3.0-only

from datetime import timedelta

from django.conf import settings
from django.test import Client
from django.utils import timezone

from projectzero.org import changes, departments, projector, teams
from projectzero.req import types
from projectzero.tests.canary.fixture import ICON, employee
from projectzero.tests.give import ORG, give, lend, take
from projectzero.tests.desk import set_people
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
    user = canary.people["viewer"]
    give(user, "reader", {"project": canary.project_a.id})
    return sign_in(user)


@persona
def in_audience_not_in_project(canary):
    return sign_in(canary.people["in_audience_not_in_project"])


@persona
def project_manager(canary):
    """Manages project A, with its fields and the access to it."""
    user = canary.people["project_manager"]
    give(user, "manager", {"project": canary.project_a.id})
    return sign_in(user)


@persona
def member_of_both_projects(canary):
    """Sees both ends of the relations between them, and reads the audit log."""
    user, _ = _in_project_a(canary, "member_of_both_projects", "editor")
    give(user, "editor", {"project": canary.project_b.id})
    give(user, ["org.audit.read"], ORG)
    return sign_in(user)


@persona
def removed_from_project(canary):
    user, grant = _in_project_a(canary, "removed_from_project", "manager")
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
    user, _ = _in_project_a(canary, "deactivated_person", "editor")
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
    with changes.change(canary.people["department_manager"], "canary") as ch:
        departments.add_member(ch, canary.department, user)
    return sign_in(user)


@persona
def team_lead(canary):
    """Leads a team of that department, which has no role anywhere."""
    user = employee(canary, "team_lead")
    with changes.change(user, "canary") as ch:
        team = teams.create(ch, name_en="Night shift", department=canary.department)
        teams.add_member(ch, team, user)
        teams.set_lead(ch, team, user, True)
    return sign_in(user)


@persona
def requester(canary):
    """Wrote all the requests but one, and may send both request types."""
    return sign_in(canary.people["requester"])


@persona
def resolver(canary):
    """On the list of both request types. Asked for something too, like any employee."""
    return sign_in(canary.people["resolver"])


@persona
def approver(canary):
    """Decides at the first step of the request that waits, and is on leave."""
    return sign_in(canary.people["approver"])


@persona
def stand_in(canary):
    """Decides there meanwhile, because the approver is on leave."""
    return sign_in(canary.people["stand_in"])


@persona
def approver_of_later_step(canary):
    """Will decide at its second step."""
    return sign_in(canary.people["approver_of_later_step"])


@persona
def manager_who_approves(canary):
    """Runs the department too, and will decide at that second step."""
    return sign_in(canary.people["manager_who_approves"])


@persona
def resolver_of_another_type(canary):
    """Has the same role in the same department, on another request type."""
    user = employee(canary, "resolver_of_another_type")
    with changes.change(canary.people["department_manager"], "canary") as ch:
        other = types.create(ch, canary.department, {"en": "Another type", "ar": ""}, ICON)
        set_people(ch, other, resolvers=[{"kind": "person", "id": user.id}])
    return sign_in(user)


@persona
def manager_of_another_department(canary):
    user = employee(canary, "manager_of_another_department")
    with changes.change(canary.workspace.owner, "canary") as ch:
        other = departments.create(ch, code="OTHER", name_en="Another desk")
    give(user, "manager", {"department": other.id})
    return sign_in(user)


@persona
def manager_of_department_a(canary):
    """Runs the department where project A is, and has no role in the project itself: the one on its department holds
    there too."""
    user = employee(canary, "manager_of_department_a")
    give(user, "manager", {"department": canary.ids["a"].department})
    return sign_in(user)


@persona
def org_admin_no_other_grant(canary):
    """Runs the organization and reads nothing inside its projects."""
    return sign_in(canary.people["org_admin_no_other_grant"])


def _with_emergency_access(canary, name, until):
    """May use emergency access and has nothing else, with one row for the item of project A."""
    user = employee(canary, name)
    lend(user, canary.item_a.id, until, granted_by=user)
    return sign_in(user)


@persona
def emergency_access(canary):
    return _with_emergency_access(canary, "emergency_access", timedelta(hours=24))


@persona
def emergency_access_expired(canary):
    return _with_emergency_access(canary, "emergency_access_expired", timedelta(0))


@persona
def console_admin(canary):
    """The emergency account: runs the installation and is in no project."""
    user = employee(canary, "console_admin")
    InstanceAdmin.objects.create(instance=Instance.objects.get(), user=user, role=20)
    client = sign_in(user)
    client.cookies[settings.ADMIN_SESSION_COOKIE_NAME] = client.cookies[settings.SESSION_COOKIE_NAME].value
    return client
