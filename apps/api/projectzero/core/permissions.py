# SPDX-License-Identifier: AGPL-3.0-only

from typing import NamedTuple

ORGANIZATION = "organization"
DEPARTMENT = "department"
FOLDER = "folder"
PROJECT = "project"
TYPE = "type"
# From the top down. A place is one of these, and a role given on one holds in every place under it.
KINDS = (ORGANIZATION, DEPARTMENT, FOLDER, PROJECT, TYPE)

ORG_PEOPLE_MANAGE = "org.people.manage"
ORG_GROUPS_MANAGE = "org.groups.manage"
ORG_DEPARTMENTS_MANAGE = "org.departments.manage"
ORG_ROLES_MANAGE = "org.roles.manage"
ORG_ACCESS_MANAGE = "org.access.manage"
ORG_ADMINS_MANAGE = "org.admins.manage"
ORG_SETTINGS_MANAGE = "org.settings.manage"
ORG_SIGNIN_MANAGE = "org.signin.manage"
ORG_EMAIL_MANAGE = "org.email.manage"
ORG_AI_MANAGE = "org.ai.manage"
ORG_AUDIT_READ = "org.audit.read"
ORG_OVERVIEW_READ = "org.overview.read"
ORG_REQUESTS_READ_SHARED = "org.requests.read_shared"
ORG_EMERGENCY_USE = "org.emergency.use"
ORG_JOBS_READ = "org.jobs.read"
ORG_PROJECT_CREATE = "org.project.create"
ORG_CLIENTS_MANAGE = "org.clients.manage"
ORG_MEETINGS_MANAGE = "org.meetings.manage"
ORG_TOKENS_MANAGE = "org.tokens.manage"
ORG_SERVICE_ACCOUNTS_MANAGE = "org.service_accounts.manage"

DEPT_SETTINGS_MANAGE = "dept.settings.manage"
DEPT_MEMBERS_MANAGE = "dept.members.manage"
DEPT_STRUCTURE_MANAGE = "dept.structure.manage"
DEPT_TYPES_MANAGE = "dept.types.manage"
DEPT_ACCESS_GRANT = "dept.access.grant"
DEPT_REQUESTS_READ_ALL = "dept.requests.read_all"
DEPT_REQUESTS_ASSIGN = "dept.requests.assign"
DEPT_REQUESTS_RESOLVE = "dept.requests.resolve"
DEPT_REQUESTS_SUBMIT_FOR = "dept.requests.submit_for"
DEPT_REQUESTS_SHARE = "dept.requests.share"

TYPE_REQUEST = "type.request"
TYPE_REQUESTS_READ = "type.requests.read"

PROJECT_READ = "project.read"
PROJECT_ITEMS_WRITE = "project.items.write"
PROJECT_MANAGE = "project.manage"
PROJECT_DELETE = "project.delete"
PROJECT_ACCESS_GRANT = "project.access.grant"
PROJECT_FIELDS_MANAGE = "project.fields.manage"
PROJECT_AUTOMATION_MANAGE = "project.automation.manage"
PROJECT_IMPORT = "project.import"
PROJECT_BASELINE_MANAGE = "project.baseline.manage"
PROJECT_REPORTS_CREATE = "project.reports.create"
PROJECT_VIEWS_MANAGE = "project.views.manage"
PROJECT_TIME_LOG = "project.time.log"
PROJECT_TIME_MANAGE = "project.time.manage"
PROJECT_MONEY_READ = "project.money.read"
PROJECT_MONEY_MANAGE = "project.money.manage"


class Permission(NamedTuple):
    # The kinds of place where it means something. Held above such a place, it counts there too.
    acts_on: frozenset
    # The Plane level (5 guest, 15 member, 20 admin) that it needs in a project.
    tier: int | None = None
    # Counts only from a grant on the very place, never from one above it.
    direct: bool = False


def _on(*kinds, tier=None, direct=False):
    return Permission(frozenset(kinds), tier, direct)


CATALOGUE = {
    ORG_PEOPLE_MANAGE: _on(ORGANIZATION),
    ORG_GROUPS_MANAGE: _on(ORGANIZATION),
    ORG_DEPARTMENTS_MANAGE: _on(ORGANIZATION),
    ORG_ROLES_MANAGE: _on(ORGANIZATION),
    ORG_ACCESS_MANAGE: _on(ORGANIZATION),
    ORG_ADMINS_MANAGE: _on(ORGANIZATION),
    ORG_SETTINGS_MANAGE: _on(ORGANIZATION),
    ORG_SIGNIN_MANAGE: _on(ORGANIZATION),
    ORG_EMAIL_MANAGE: _on(ORGANIZATION),
    ORG_AI_MANAGE: _on(ORGANIZATION),
    ORG_AUDIT_READ: _on(ORGANIZATION),
    ORG_OVERVIEW_READ: _on(ORGANIZATION),
    ORG_REQUESTS_READ_SHARED: _on(ORGANIZATION),
    ORG_EMERGENCY_USE: _on(ORGANIZATION),
    ORG_JOBS_READ: _on(ORGANIZATION),
    ORG_PROJECT_CREATE: _on(ORGANIZATION),
    ORG_CLIENTS_MANAGE: _on(ORGANIZATION),
    ORG_MEETINGS_MANAGE: _on(ORGANIZATION),
    ORG_TOKENS_MANAGE: _on(ORGANIZATION),
    ORG_SERVICE_ACCOUNTS_MANAGE: _on(ORGANIZATION),
    DEPT_SETTINGS_MANAGE: _on(DEPARTMENT),
    DEPT_MEMBERS_MANAGE: _on(DEPARTMENT),
    DEPT_STRUCTURE_MANAGE: _on(DEPARTMENT, FOLDER),
    DEPT_TYPES_MANAGE: _on(DEPARTMENT, FOLDER, TYPE),
    DEPT_ACCESS_GRANT: _on(DEPARTMENT, FOLDER, TYPE),
    DEPT_REQUESTS_READ_ALL: _on(TYPE),
    DEPT_REQUESTS_ASSIGN: _on(TYPE),
    DEPT_REQUESTS_RESOLVE: _on(TYPE),
    DEPT_REQUESTS_SUBMIT_FOR: _on(TYPE),
    DEPT_REQUESTS_SHARE: _on(TYPE),
    TYPE_REQUEST: _on(TYPE),
    # Reading a department or a folder never opens a request.
    TYPE_REQUESTS_READ: _on(TYPE, direct=True),
    PROJECT_READ: _on(PROJECT, tier=5),
    PROJECT_ITEMS_WRITE: _on(PROJECT, tier=15),
    PROJECT_MANAGE: _on(PROJECT, tier=20),
    PROJECT_DELETE: _on(PROJECT, tier=20),
    PROJECT_ACCESS_GRANT: _on(PROJECT, tier=20),
    PROJECT_FIELDS_MANAGE: _on(PROJECT),
    PROJECT_AUTOMATION_MANAGE: _on(PROJECT),
    PROJECT_IMPORT: _on(PROJECT),
    PROJECT_BASELINE_MANAGE: _on(PROJECT),
    PROJECT_REPORTS_CREATE: _on(PROJECT),
    PROJECT_VIEWS_MANAGE: _on(PROJECT),
    PROJECT_TIME_LOG: _on(PROJECT),
    PROJECT_TIME_MANAGE: _on(PROJECT),
    PROJECT_MONEY_READ: _on(PROJECT),
    PROJECT_MONEY_MANAGE: _on(PROJECT),
}


def tier_of(keys):
    """The level in Plane that a role with these keys gives in a project: the highest that one of them needs, and 5
    for a project key that needs none, because nothing in a project can be done without reading it. None without a
    project key."""
    needs = [CATALOGUE[key].tier or 5 for key in keys if key in CATALOGUE and PROJECT in CATALOGUE[key].acts_on]
    return max(needs, default=None)


class BuiltinRole(NamedTuple):
    keys: frozenset

    @property
    def tier(self):
        return tier_of(self.keys)


ADMIN = frozenset(key for key in CATALOGUE if key.startswith("org.") and key != ORG_ADMINS_MANAGE)
OWNER = ADMIN | {ORG_ADMINS_MANAGE}
READER = frozenset({TYPE_REQUESTS_READ, PROJECT_READ})
EDITOR = frozenset({PROJECT_READ, PROJECT_ITEMS_WRITE, PROJECT_TIME_LOG})
MAINTAINER = EDITOR | {
    DEPT_STRUCTURE_MANAGE,
    PROJECT_MANAGE,
    PROJECT_FIELDS_MANAGE,
    PROJECT_IMPORT,
    PROJECT_BASELINE_MANAGE,
    PROJECT_REPORTS_CREATE,
}
MANAGER = (
    MAINTAINER
    | READER
    | {key for key in CATALOGUE if key.startswith("dept.")}
    | {key for key in CATALOGUE if key.startswith("project.")}
)

BUILTIN_ROLES = {
    "requester": BuiltinRole(frozenset({TYPE_REQUEST})),
    "reader": BuiltinRole(READER),
    "editor": BuiltinRole(EDITOR),
    "resolver": BuiltinRole(frozenset({DEPT_REQUESTS_RESOLVE, DEPT_REQUESTS_SUBMIT_FOR})),
    "maintainer": BuiltinRole(frozenset(MAINTAINER)),
    "manager": BuiltinRole(frozenset(MANAGER)),
    "admin": BuiltinRole(ADMIN),
    "owner": BuiltinRole(OWNER),
}

# What may be given on the organization: nothing there opens a request or manages a place.
ON_THE_ORGANIZATION = OWNER | BUILTIN_ROLES["requester"].keys | READER | EDITOR
