# SPDX-License-Identifier: AGPL-3.0-only

from typing import NamedTuple

ORGANIZATION = "organization"
DEPARTMENT = "department"
PROJECT = "project"

ORG_PEOPLE_MANAGE = "org.people.manage"
ORG_GROUPS_MANAGE = "org.groups.manage"
ORG_DEPARTMENTS_MANAGE = "org.departments.manage"
ORG_ROLES_MANAGE = "org.roles.manage"
ORG_ACCESS_MANAGE = "org.access.manage"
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

DEPT_SETTINGS_MANAGE = "dept.settings.manage"
DEPT_MEMBERS_MANAGE = "dept.members.manage"
DEPT_TYPES_MANAGE = "dept.types.manage"
DEPT_ACCESS_GRANT = "dept.access.grant"
DEPT_REQUESTS_READ_ALL = "dept.requests.read_all"
DEPT_REQUESTS_ASSIGN = "dept.requests.assign"
DEPT_REQUESTS_RESOLVE = "dept.requests.resolve"
DEPT_REQUESTS_SUBMIT_FOR = "dept.requests.submit_for"
DEPT_REQUESTS_SHARE = "dept.requests.share"

PROJECT_READ = "project.read"
PROJECT_ITEMS_WRITE = "project.items.write"
PROJECT_MANAGE = "project.manage"
PROJECT_ACCESS_GRANT = "project.access.grant"
PROJECT_FIELDS_MANAGE = "project.fields.manage"
PROJECT_AUTOMATION_MANAGE = "project.automation.manage"
PROJECT_IMPORT = "project.import"
PROJECT_BASELINE_MANAGE = "project.baseline.manage"
PROJECT_REPORTS_CREATE = "project.reports.create"
PROJECT_TIME_LOG = "project.time.log"
PROJECT_TIME_MANAGE = "project.time.manage"
PROJECT_MONEY_READ = "project.money.read"
PROJECT_MONEY_MANAGE = "project.money.manage"


class Permission(NamedTuple):
    place_type: str
    # The Plane level (5 guest, 15 member, 20 admin) a project role needs before it can hold this permission.
    tier: int | None = None


CATALOGUE = {
    ORG_PEOPLE_MANAGE: Permission(ORGANIZATION),
    ORG_GROUPS_MANAGE: Permission(ORGANIZATION),
    ORG_DEPARTMENTS_MANAGE: Permission(ORGANIZATION),
    ORG_ROLES_MANAGE: Permission(ORGANIZATION),
    ORG_ACCESS_MANAGE: Permission(ORGANIZATION),
    ORG_SETTINGS_MANAGE: Permission(ORGANIZATION),
    ORG_SIGNIN_MANAGE: Permission(ORGANIZATION),
    ORG_EMAIL_MANAGE: Permission(ORGANIZATION),
    ORG_AI_MANAGE: Permission(ORGANIZATION),
    ORG_AUDIT_READ: Permission(ORGANIZATION),
    ORG_OVERVIEW_READ: Permission(ORGANIZATION),
    ORG_REQUESTS_READ_SHARED: Permission(ORGANIZATION),
    ORG_EMERGENCY_USE: Permission(ORGANIZATION),
    ORG_JOBS_READ: Permission(ORGANIZATION),
    ORG_PROJECT_CREATE: Permission(ORGANIZATION),
    ORG_CLIENTS_MANAGE: Permission(ORGANIZATION),
    ORG_MEETINGS_MANAGE: Permission(ORGANIZATION),
    DEPT_SETTINGS_MANAGE: Permission(DEPARTMENT),
    DEPT_MEMBERS_MANAGE: Permission(DEPARTMENT),
    DEPT_TYPES_MANAGE: Permission(DEPARTMENT),
    DEPT_ACCESS_GRANT: Permission(DEPARTMENT),
    DEPT_REQUESTS_READ_ALL: Permission(DEPARTMENT),
    DEPT_REQUESTS_ASSIGN: Permission(DEPARTMENT),
    DEPT_REQUESTS_RESOLVE: Permission(DEPARTMENT),
    DEPT_REQUESTS_SUBMIT_FOR: Permission(DEPARTMENT),
    DEPT_REQUESTS_SHARE: Permission(DEPARTMENT),
    PROJECT_READ: Permission(PROJECT, 5),
    PROJECT_ITEMS_WRITE: Permission(PROJECT, 15),
    PROJECT_MANAGE: Permission(PROJECT, 20),
    PROJECT_ACCESS_GRANT: Permission(PROJECT, 20),
    PROJECT_FIELDS_MANAGE: Permission(PROJECT),
    PROJECT_AUTOMATION_MANAGE: Permission(PROJECT),
    PROJECT_IMPORT: Permission(PROJECT),
    PROJECT_BASELINE_MANAGE: Permission(PROJECT),
    PROJECT_REPORTS_CREATE: Permission(PROJECT),
    PROJECT_TIME_LOG: Permission(PROJECT),
    PROJECT_TIME_MANAGE: Permission(PROJECT),
    PROJECT_MONEY_READ: Permission(PROJECT),
    PROJECT_MONEY_MANAGE: Permission(PROJECT),
}


class BuiltinRole(NamedTuple):
    place_type: str
    tier: int | None
    keys: frozenset


BUILTIN_ROLES = {
    "org_admin": BuiltinRole(
        ORGANIZATION,
        None,
        frozenset(
            {
                ORG_PEOPLE_MANAGE,
                ORG_GROUPS_MANAGE,
                ORG_DEPARTMENTS_MANAGE,
                ORG_ROLES_MANAGE,
                ORG_ACCESS_MANAGE,
                ORG_SETTINGS_MANAGE,
                ORG_SIGNIN_MANAGE,
                ORG_EMAIL_MANAGE,
                ORG_AI_MANAGE,
                ORG_AUDIT_READ,
                ORG_OVERVIEW_READ,
                ORG_REQUESTS_READ_SHARED,
                ORG_EMERGENCY_USE,
                ORG_JOBS_READ,
                ORG_PROJECT_CREATE,
                ORG_CLIENTS_MANAGE,
                ORG_MEETINGS_MANAGE,
            }
        ),
    ),
    "department_manager": BuiltinRole(
        DEPARTMENT,
        None,
        frozenset(
            {
                DEPT_SETTINGS_MANAGE,
                DEPT_MEMBERS_MANAGE,
                DEPT_TYPES_MANAGE,
                DEPT_ACCESS_GRANT,
                DEPT_REQUESTS_READ_ALL,
                DEPT_REQUESTS_ASSIGN,
                DEPT_REQUESTS_RESOLVE,
                DEPT_REQUESTS_SUBMIT_FOR,
                DEPT_REQUESTS_SHARE,
            }
        ),
    ),
    "resolver": BuiltinRole(
        DEPARTMENT,
        None,
        frozenset(
            {
                DEPT_REQUESTS_RESOLVE,
            }
        ),
    ),
    "project_manager": BuiltinRole(
        PROJECT,
        20,
        frozenset(
            {
                PROJECT_READ,
                PROJECT_ITEMS_WRITE,
                PROJECT_MANAGE,
                PROJECT_ACCESS_GRANT,
                PROJECT_FIELDS_MANAGE,
                PROJECT_AUTOMATION_MANAGE,
                PROJECT_IMPORT,
                PROJECT_BASELINE_MANAGE,
                PROJECT_REPORTS_CREATE,
                PROJECT_TIME_LOG,
                PROJECT_TIME_MANAGE,
                PROJECT_MONEY_READ,
                PROJECT_MONEY_MANAGE,
            }
        ),
    ),
    "member": BuiltinRole(
        PROJECT,
        15,
        frozenset(
            {
                PROJECT_READ,
                PROJECT_ITEMS_WRITE,
                PROJECT_TIME_LOG,
            }
        ),
    ),
    "viewer": BuiltinRole(
        PROJECT,
        5,
        frozenset(
            {
                PROJECT_READ,
            }
        ),
    ),
}
