# SPDX-License-Identifier: AGPL-3.0-only

"""Who manages a department or a project, and the rule that no change leaves a department without a manager or the
organization without an org admin (FR-02.6, FR-03.3).

The manager of a department holds `dept.access.grant` through a grant on the department itself (design 6.5). A Manager
of a folder or of one type manages there and not the department.
"""

from orgdesk.core.errors import Conflict
from orgdesk.core.permissions import (
    DEPARTMENT,
    DEPT_ACCESS_GRANT,
    ORG_ACCESS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_ACCESS_GRANT,
)
from orgdesk.org import audience, changes, people
from orgdesk.org.access import read
from orgdesk.org.models import Department


def department_managers(department_id):
    """The IDs of the active people who hold `dept.access.grant` on the department itself, through any audience."""
    grants = _manager_grants().filter(department=department_id)
    return audience.members(*grants.values_list("audience_id", flat=True))


def managed_by(user_id):
    """The IDs of the departments that the person manages."""
    grants = _manager_grants().filter(audience__in=audience.audiences_of(user_id))
    return set(grants.values_list("department_id", flat=True))


def project_managers(project_id):
    """The IDs of the active holders of `project.access.grant` there, from a grant on the project or above it."""
    return read.holders(PROJECT_ACCESS_GRANT, {PROJECT: project_id})


def ensure_manager_remains(ch, department):
    """Refuse a change that takes the last manager from a department.

    This runs by itself for every department at the end of every change, whatever the change was, so a manager can be
    replaced in one change. Call it only to refuse earlier. A department that had no manager may stay without one.
    """
    if department.id in ch.before["managed"] and not department_managers(department.id):
        raise Conflict("last_manager", {"department": str(department.id)}, message_key="access.last_manager")


@changes.at_start
def _remember(ch):
    ch.before["managed"] = _managed_departments()
    ch.before["org_admins"] = _org_admins()


@changes.before_commit
def _someone_remains(ch):
    for department in Department.objects.filter(id__in=ch.before["managed"] - _managed_departments()):
        ensure_manager_remains(ch, department)
    if ch.before["org_admins"] and not _org_admins():
        raise Conflict("last_org_admin", message_key="access.last_org_admin")


def _org_admins():
    """The emergency account of the console is not one of them: it has no grants."""
    return read.holders(ORG_ACCESS_MANAGE, {ORGANIZATION: True})


def _managed_departments():
    with_people = audience.entries_of(people.active()).values("audience")
    return set(_manager_grants().filter(audience__in=with_people).values_list("department_id", flat=True))


def _manager_grants():
    on_departments = read.live_grants().filter(place_type=DEPARTMENT)
    return on_departments.filter(role__permissions__contains=[DEPT_ACCESS_GRANT])
