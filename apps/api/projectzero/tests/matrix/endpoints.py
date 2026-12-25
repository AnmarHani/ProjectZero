# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from typing import NamedTuple

from projectzero.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT, TYPE

PZ = "/api/pz/"
WORKSPACE = "/api/workspaces/northwind/"
PROJECT_URL = WORKSPACE + "projects/{project_id}/"
REQUEST = PZ + "requests/{request_id}/"
REQUEST_TYPE = PZ + "departments/{department_id}/request-types/"
DEPT = PZ + "departments/{department_id}/"
WORK_ITEM = PZ + "projects/{project_id}/items/{issue_id}/"


class Endpoint(NamedTuple):
    method: str
    address: str
    place: str = ORGANIZATION
    body: dict | None = None
    allowed: int = 200
    denied: int = 403
    prerequisites: tuple[str, ...] = ()


# A representative real endpoint for every permission currently used. Any separate visibility
# or Plane membership requirement is held on both sides of the test.
ENDPOINTS = {
    "org.people.manage": Endpoint("PATCH", PZ + "people/{person_id}/", body={"locale": "ar"}),
    "org.groups.manage": Endpoint("POST", PZ + "teams/", body={"name": {"en": "Design", "ar": ""}}, allowed=201),
    "org.departments.manage": Endpoint(
        "POST", PZ + "departments/", body={"code": "OPS", "name": {"en": "Operations", "ar": ""}}, allowed=201
    ),
    "org.roles.manage": Endpoint(
        "POST", PZ + "roles/", body={"name": {"en": "Accountant"}, "permissions": ["project.money.read"]}, allowed=201
    ),
    "org.admins.manage": Endpoint("POST", PZ + "org/owner/transfer/", body={"user_id": "person_id", "confirm": True}),
    "org.access.manage": Endpoint("GET", PZ + "places/"),
    "org.settings.manage": Endpoint("PUT", PZ + "settings/organization/", body={"currency": "EUR"}),
    "org.signin.manage": Endpoint("GET", PZ + "settings/sign-in/"),
    "org.email.manage": Endpoint("GET", PZ + "settings/email/"),
    "org.ai.manage": Endpoint("GET", PZ + "settings/ai/"),
    "org.audit.read": Endpoint("GET", PZ + "audit/actions/"),
    "org.overview.read": Endpoint("GET", PZ + "overview/"),
    "org.requests.read_shared": Endpoint("GET", REQUEST, denied=404),
    "org.emergency.use": Endpoint(
        "POST", PZ + "items/{item_number}/emergency-access/", body={"reason": "Assist the project manager"}, allowed=201
    ),
    "org.jobs.read": Endpoint("GET", PZ + "jobs/failed/"),
    "org.project.create": Endpoint(
        "POST", WORKSPACE + "projects/", body={"name": "New project", "identifier": "NEW", "network": 0}, allowed=201
    ),
    "org.clients.manage": Endpoint("POST", PZ + "clients/", body={"name": "Harbour Hotels"}, allowed=201),
    "org.meetings.manage": Endpoint("GET", PZ + "settings/meetings/"),
    "org.tokens.manage": Endpoint("GET", PZ + "tokens/"),
    "org.service_accounts.manage": Endpoint("GET", PZ + "service-accounts/"),
    "dept.settings.manage": Endpoint("GET", DEPT, DEPARTMENT),
    "dept.members.manage": Endpoint("GET", DEPT + "members/", DEPARTMENT),
    "dept.structure.manage": Endpoint(
        "POST", DEPT + "folders/", DEPARTMENT, body={"name": {"en": "Plans", "ar": ""}}, allowed=201, denied=404
    ),
    "dept.types.manage": Endpoint("GET", REQUEST_TYPE, DEPARTMENT),
    "dept.access.grant": Endpoint("GET", PZ + "grants/?place={department_place}", DEPARTMENT),
    "dept.requests.read_all": Endpoint("GET", REQUEST, TYPE, denied=404),
    "dept.requests.assign": Endpoint(
        "POST", REQUEST + "assign/", TYPE, body={"resolver": None}, prerequisites=("type.requests.read",)
    ),
    "dept.requests.resolve": Endpoint("POST", REQUEST + "take/", TYPE, body={}, denied=404),
    "dept.requests.submit_for": Endpoint(
        "POST",
        PZ + "requests/",
        TYPE,
        body={"type": "request_type_id", "title": "Equipment", "requester": "person_id"},
        allowed=201,
        denied=404,
    ),
    "dept.requests.share": Endpoint(
        "POST", REQUEST + "share/", TYPE, body={"reason": "Matrix"}, prerequisites=("type.requests.read",)
    ),
    "type.request": Endpoint(
        "POST", PZ + "requests/", TYPE, body={"type": "request_type_id", "title": "Equipment"}, allowed=201, denied=404
    ),
    "type.requests.read": Endpoint("GET", REQUEST, TYPE, denied=404),
    "project.read": Endpoint("GET", PZ + "projects/{project_id}/task-types/", PROJECT, denied=404),
    "project.automation.manage": Endpoint(
        "GET", PZ + "automation/options/?project={project_id}", PROJECT, prerequisites=("project.read",)
    ),
    "project.views.manage": Endpoint(
        "POST",
        PROJECT_URL + "views/",
        PROJECT,
        body={"name": "Shared plan", "access": 1},
        allowed=201,
        prerequisites=("project.read",),
    ),
    "project.reports.create": Endpoint(
        "PATCH",
        PZ + "dashboards/{dashboard_id}/",
        PROJECT,
        body={"sharing": {"view": [{"kind": "person", "id": "person_id"}], "edit": []}},
        prerequisites=("project.read",),
    ),
    "project.items.write": Endpoint(
        "PUT", WORK_ITEM + "task-type/", PROJECT, body={"type_id": None}, prerequisites=("project.read",)
    ),
    "project.manage": Endpoint(
        "PATCH", PROJECT_URL, PROJECT, body={"name": "Renamed"}, prerequisites=("project.read", "project.items.write")
    ),
    "project.delete": Endpoint(
        "DELETE", PROJECT_URL, PROJECT, allowed=204, prerequisites=("project.read", "project.manage")
    ),
    "project.access.grant": Endpoint("GET", PZ + "grants/?place={project_place}", PROJECT),
    "project.fields.manage": Endpoint(
        "POST",
        PZ + "fields/",
        PROJECT,
        body={"scope": {"project": "project_id"}, "type": "text", "name": {"en": "Budget", "ar": ""}},
        allowed=201,
        denied=404,
    ),
    "project.money.read": Endpoint(
        "GET", PZ + "projects/{project_id}/budget/", PROJECT, denied=404, prerequisites=("project.read",)
    ),
    "project.money.manage": Endpoint(
        "PUT",
        PZ + "projects/{project_id}/budget/",
        PROJECT,
        body={"amount": "1250", "currency": "SAR"},
        prerequisites=("project.read", "project.money.read"),
    ),
    "project.time.log": Endpoint(
        "POST",
        PZ + "items/{issue_id}/time/",
        PROJECT,
        body={"entry_date": "today", "minutes": 15},
        allowed=201,
        prerequisites=("project.read",),
    ),
    "project.time.manage": Endpoint(
        "PUT",
        PZ + "projects/{project_id}/time/lock/",
        PROJECT,
        body={"locked_until": "today"},
        prerequisites=("project.read",),
    ),
}
