# SPDX-License-Identifier: AGPL-3.0-only

import json
import re
from types import SimpleNamespace
from typing import NamedTuple

from django.utils import timezone

from orgdesk.org.gate.decisions import decision_for
from orgdesk.org.gate.patterns import all_patterns, methods_of
from orgdesk.tests.canary.fixture import SLUG

# Method and address -> why the sweep does not call it.
SKIPPED = {}

# Side -> the sides whose IDs a curious person would send to its addresses.
OTHERS = {"a": "bq", "b": "aq", "q": "a"}

# What `<uuid:pk>` means, by the part of the address before it.
PK = {
    "projects": "project",
    "issues": "issue",
    "inbox-issues": "intake_issue",
    "attachments": "file",
    "cycles": "cycle",
    "archived-cycles": "archived_cycle",
    "modules": "module",
    "archived-modules": "archived_module",
    "members": "membership",
    "invitations": "invitation",
    "states": "state",
    "views": "view",
    "versions": "page_version",
    "description-versions": "description_version",
    "draft-issues": "draft",
    "<uuid:project_id>": "file",
}
PARAMETERS = {
    "project_id": "project",
    "issue_id": "issue",
    "work_item_id": "issue",
    "asset_id": "file",
    "page_id": "page",
    "user_id": "person",
    "member_id": "person",
    "cycle_id": "cycle",
    "module_id": "module",
    "estimate_id": "estimate",
    "comment_id": "comment",
    "favorite_id": "folder",
    "folder_id": "place_folder",
    "task_id": "personal_task",
    "department_id": "department",
    "team_id": "team",
    "join_id": "team_join",
    "role_id": "role",
    "grant_id": "grant",
    "type_id": "request_type",
    "request_id": "request",
    "ref": "request",
    "number": "item_number",
    "field_id": "field",
    "assignment_id": "assignment",
    "dashboard_id": "dashboard",
    "card_id": "card",
    "template_id": "template",
    "version": "template_version",
    "run_id": "template_run",
    "schedule_id": "template_schedule",
    "entry_id": "time_entry",
    "project_identifier": "identifier",
    "issue_identifier": "number",
}
# Addresses where the general rule above is wrong.
SPECIAL = {
    "issues/<uuid:pk>/archive/": {"pk": "archived_issue"},
    "intake-work-items/<uuid:work_item_id>/description-versions/": {"work_item_id": "intake_issue"},
    "intake-work-items/<uuid:work_item_id>/description-versions/<uuid:pk>/": {
        "work_item_id": "intake_issue",
        "pk": "intake_description_version",
    },
    "api/workspaces/<str:slug>/views/<uuid:pk>/": {"pk": "workspace_view"},
    "api/workspaces/<str:slug>/members/<uuid:pk>/": {"pk": "workspace_membership"},
}

_ITEM = "expand=issue_relation,issue_related,issue_link,issue_attachments,issue_reactions,parent,labels,state"
_GROUPED = "group_by=priority&sub_group_by=state_id"
# Sorted by the field that only managers may see, which must not change what anybody else gets (TK-208).
_BY_FIELD = "order_by=-customproperty_{limited_field}&" + _GROUPED
# Grouped by that field, and one group of it as the web loads more, which must not change it either (TK-210).
_IN_FIELD = "group_by=customproperty_{limited_field}&field_group=customproperty_{limited_field}:None"
# A condition on the open field of project A, and on its field for managers only.
_FILTERS = [f'filters={{{{"customproperty_{{{name}}}__icontains":"CANARY"}}}}' for name in ("field", "limited_field")]
_AUDIT = [
    "actor={person}",
    "target={identifier}-{number}",
    "target=work_item:{issue}",
    'place={{"project":"{project}"}}',
    "action=work_item.deleted",
]
# End of an address -> query strings to call it with, besides none. Words in braces are IDs of the fixture.
QUERIES = {
    "projects/<uuid:project_id>/issues/": [_ITEM, _GROUPED, _BY_FIELD, _IN_FIELD, *_FILTERS],
    "/issues-detail/": [_ITEM],
    "/issues/list/": ["issues={issue}", "issues={issue}&" + _ITEM],
    "projects/<uuid:project_id>/issues/<uuid:pk>/": [_ITEM],
    "<str:project_identifier>-<str:issue_identifier>/": [_ITEM],
    "/cycle-issues/": [_ITEM, _GROUPED, _BY_FIELD, _IN_FIELD],
    "/modules/<uuid:module_id>/issues/": [_ITEM, _GROUPED, _BY_FIELD, _IN_FIELD],
    "/archived-issues/": [_GROUPED, _BY_FIELD, _IN_FIELD],
    "/v2/issues/": ["description=true"],
    "/history/": ["activity_type=issue-comment", "activity_type=issue-property"],
    "/cycles/<uuid:cycle_id>/analytics/": ["type=points"],
    "<str:slug>/issues/": [_GROUPED, _BY_FIELD, _IN_FIELD, *_FILTERS],
    "/user-issues/<uuid:user_id>/": ["assignees={person}", _GROUPED, _BY_FIELD, _IN_FIELD],
    "/search/": ["search=CANARY&workspace_search=true", "search=CANARY&project_id={project}"],
    "/entity-search/": [
        "query=CANARY&count=50&query_type=user_mention,project,issue,cycle,module,page",
        "query=CANARY&count=50&query_type=user_mention,issue,cycle,module,page&project_id={project}",
    ],
    "/search-issues/": [
        "search=CANARY&workspace_search=true",
        "search=CANARY&issue_relation=true&issue_id={issue}&workspace_search=true",
        "search=CANARY&parent=true&issue_id={issue}&workspace_search=true",
    ],
    "/advance-analytics/": ["tab=work-items", "project_ids={project}"],
    "/advance-analytics-stats/": ["type=work-items", "project_ids={project}", "cycle_id={cycle}", "module_id={module}"],
    "/advance-analytics-charts/": [
        "type=work-items",
        "type=projects",
        "type=custom-work-items&x_axis=STATES&group_by=PRIORITY",
        "type=custom-work-items&x_axis=LABELS&project_ids={project}",
    ],
    "/project-stats/": ["project_ids={project}"],
    "api/od/time/week/": ["start=2026-11-02"],
    "/recent-visits/": ["entity_name=issue", "entity_name=page", "entity_name=project"],
    "/live-access/": ["action=view", "action=edit"],
    "/users/notifications/": [f"type={type}" for type in ("assigned", "created", "subscribed", "requests")]
    + ["per_page=10&cursor=10:0:0"],
    "/user-activity/<uuid:user_id>/": ["project={project}"],
    "/projects/": ["per_page=10&cursor=10:0:0"],
    "/project-identifiers/": ["name={identifier}"],
    "projects/<uuid:project_id>/members/": ["audiences=true"],
    "<str:slug>/members/": ["include_inactive=1"],
    "<str:slug>/stickies/": ["pinned=true"],
    "/export-issues/": ["per_page=10&cursor=10:0:0"],
    "api/od/grants/": [
        'place={{"project":"{project}"}}',
        'place={{"department":"{department}"}}',
        'place={{"organization":true}}',
    ],
    "api/od/access/explain/": [
        'person={person}&place={{"project":"{project}"}}',
        'person={person}&place={{"organization":true}}',
        "person={person}&item={issue}",
    ],
    "api/od/fields/": [
        f"place={{{{{place}}}}}{manage}"
        for place in ('"project":"{project}"', '"department":"{department}"', '"organization":true')
        for manage in ("", "&manage=1")
    ],
    "api/od/fields/<uuid:field_id>/": ["confirm=1"],
    "api/od/audit/": _AUDIT,
    "api/od/templates/": ["project={project}", "origin=shared", "q=CANARY"],
    "api/od/templates/<uuid:template_id>/": ["version=1"],
    "api/od/templates/from/": ["preview=1"],
    "api/od/template-schedules/": ["project={project}"],
    "api/od/audit/export/": _AUDIT,
    "cards/<uuid:card_id>/data.csv": ['filters={{"customproperty_{limited_field}__icontains":"CANARY"}}'],
}
_EXPORT_COLUMNS = [
    "state",
    "priority",
    "assignee",
    "labels",
    "modules",
    "cycle",
    "start_date",
    "due_date",
    "estimate",
    "created_on",
    "updated_on",
    "link",
    "attachment_count",
    "sub_issue_count",
]
# Method and end of an address -> bodies. `other` is one of `OTHERS`.
BODIES = {
    "POST /issue-relation/": [{"relation_type": "blocking", "issues": ["{other.issue}"]}],
    "POST /sub-issues/": [{"sub_issue_ids": ["{other.issue}"]}],
    "POST /export/": [{"date": "{today}"}],
    "POST api/od/ai/assistant/ask": [{"text": "How do I send a request?", "where": {"project": "{other.project}"}}],
    "POST api/od/grants/": [
        {"role": "{role}", "audience": [{"kind": "team", "id": "{other.team}"}], "place": {"project": "{project}"}}
    ],
    "PATCH api/od/roles/<uuid:role_id>/": [{"tier": 5}],
    "POST api/od/departments/<uuid:department_id>/folders/": [{"name": {"en": "x"}}],
    "PATCH api/od/folders/<uuid:folder_id>/": [{"name": {"en": "x"}}],
    "PUT api/od/departments/<uuid:department_id>/home/": [
        {"about": {"en": "x"}, "links": [], "pins": ["{page}", "{private_page}"]},
        {"about": {"en": "x"}, "links": [], "pins": ["{other.page}"]},
    ],
    "PUT api/od/places/": [
        {"kind": "project", "id": "{project}", "department": "{department}", "folder": "{place_folder}"},
        {"kind": "project", "id": "{other.project}", "department": "{department}"},
        {"kind": "type", "id": "{request_type}", "department": "{department}", "before": "{place_folder}"},
        {"kind": "folder", "id": "{place_folder}", "department": "{department}", "before": "{project}"},
    ],
    "PATCH api/od/teams/<uuid:team_id>/": [{"department": "{other.department}"}],
    "PATCH api/od/teams/<uuid:team_id>/members/": [{"person": "{person}", "is_lead": True}],
    "PATCH api/od/request-types/<uuid:type_id>/": [{"admins_can_read": True}],
    "POST api/od/items/<str:number>/emergency-access/": [{"reason": "x"}],
    "POST api/od/requests/": [{"type": "{request_type}", "title": "x"}],
    "PATCH api/od/requests/<str:ref>/": [{"title": "x"}],
    "POST api/od/requests/<uuid:request_id>/assign/": [{"resolver": None}],
    "POST api/od/requests/<uuid:request_id>/priority/": [{"priority": "high"}],
    "POST api/od/requests/<uuid:request_id>/status/": [{"status": "resolved"}],
    "POST api/od/requests/<uuid:request_id>/comments/": [
        {"body": "x", "private": False},
        {"body": "x", "private": True},
    ],
    # Not enough for a new field: that would have another ID each time.
    "POST api/od/fields/": [{"scope": {"project": "{project}"}}],
    "PATCH api/od/fields/<uuid:field_id>/": [{"required": True}],
    "POST api/od/items/values/read/": [{"ids": ["{issue}", "{other.issue}"]}],
    "PUT api/od/items/<uuid:issue_id>/values/": [{"{field}": "x"}, {"{limited_field}": "x"}, {}],
    "POST api/od/meetings/read/": [{"ids": ["{issue}", "{other.issue}"]}],
    "POST api/od/meetings/ended/<uuid:issue_id>/": [{"answer": "later"}],
    # Without a name, so that only the preview saves nothing and answers.
    "PUT api/od/templates/<uuid:template_id>/hidden/": [{"hidden": False}],
    "PATCH api/od/template-schedules/<uuid:schedule_id>/": [{"state": "paused"}, {"ahead_days": 1}],
    "POST api/od/template-schedules/": [
        {
            "template": "{template}",
            "project": "{project}",
            "repeat": {"unit": "day"},
            "values": {"who": {"value": "x"}},
        }
    ],
    "POST api/od/templates/from/": [
        {"source": {"kind": "work_item", "id": "{issue}"}, "people_as_variables": True, "name": {"en": ""}},
        {"source": {"kind": "cycle", "id": "{cycle}"}, "name": {"en": ""}},
        {"source": {"kind": "project", "id": "{project}"}, "people_as_variables": True, "name": {"en": ""}},
    ],
    "POST api/od/made-from/read/": [
        {
            "work_items": ["{issue}", "{other.issue}"],
            "cycles": ["{cycle}", "{other.cycle}"],
            "projects": ["{project}", "{other.project}"],
        }
    ],
    # CSV, so that the texts can be read: an Excel file is zipped.
    "POST api/od/exports/work-items/": [
        {
            "project": "{project}",
            "format": "csv",
            "params": {"sub_issue": "true"},
            "columns": [*_EXPORT_COLUMNS, "customproperty_{field}", "customproperty_{limited_field}"],
        },
        {"project": "{project}", "cycle": "{cycle}", "format": "csv", "columns": _EXPORT_COLUMNS},
        {"project": "{project}", "module": "{module}", "format": "csv", "columns": _EXPORT_COLUMNS},
        {"project": "{project}", "view": "{view}", "format": "csv"},
        {"project": "{project}", "cycle": "{other.cycle}", "format": "csv"},
        {"project": "{other.project}", "format": "csv"},
        {
            "view": "{workspace_view}",
            "format": "csv",
            "params": {"sub_issue": "true"},
            "columns": [*_EXPORT_COLUMNS, "customproperty_{field}", "customproperty_{limited_field}"],
        },
    ],
    "PUT api/od/items/<uuid:issue_id>/meeting/": [
        {"starts_at": "2027-01-10T09:00:00Z", "ends_at": "2027-01-10T10:00:00Z", "people": [{"name": "x"}]}
    ],
    "POST api/od/items/<uuid:issue_id>/time/": [{"entry_date": "{today}", "minutes": 15, "note": "x"}],
    "PATCH api/od/time/entries/<uuid:entry_id>/": [{"minutes": 45, "note": "x"}],
    "PUT api/od/projects/<uuid:project_id>/time/lock/": [{"locked_until": "{today}"}, {"locked_until": None}],
    "POST api/od/approvals/<uuid:assignment_id>/decide/": [
        {"decision": "approve"},
        {"decision": "send_back", "comment": "x"},
    ],
    "POST api/od/dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data/": [
        {"filters": {}},
        {"filters": {"customproperty_{limited_field}__icontains": "CANARY"}},
    ],
    "POST api/od/dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/items/": [
        {"filters": {}, "group": None, "cursor": 0, "per_page": 50},
    ],
    "POST api/od/dashboards/preview/": [
        {
            "kind": "bar",
            "spec": {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "project_id"}},
            "filters": {},
        },
        {
            "kind": "bar",
            "spec": {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "labels__id"}},
            "filters": {},
        },
        {
            "kind": "number",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "count"}],
                "filters": {"project_id": "{other.project}"},
            },
            "filters": {},
        },
        {
            "kind": "number",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "sum", "key": "customproperty_{limited_field}"}],
            },
            "filters": {},
        },
        {
            "kind": "bar",
            "spec": {"source": "requests", "measures": [{"fn": "count"}], "group_by": {"key": "department"}},
            "filters": {},
        },
        {
            "kind": "bar",
            "spec": {"source": "requests", "measures": [{"fn": "count"}], "group_by": {"key": "type"}},
            "filters": {},
        },
        {
            "kind": "number",
            "spec": {"source": "requests", "measures": [{"fn": "avg", "key": "time_to_resolve_hours"}]},
            "filters": {},
        },
    ],
    "PATCH api/instances/": [{"instance_name": "x"}],
}

_FILE_ID = "It tells that a file with this ID exists. The ID is random and shown only with the file"
_WHO_HAS_ACCESS = "Org admins see and decide who has a role in any project, and nothing of its content"
_USES_OF_A_TEAM = (
    "Whoever manages teams sees in how many closed places one is used, because that keeps it from deletion"
)
_OPENS_IT = "They may open the request that was sent, so it is refused in another way than one that does not exist"
_HAS_ASKED = "They asked for something in this queue"
_MAY_ASK = "They may send the request type"
_RESOLVES = "They resolve what is asked for in this queue"
_MANAGES = "They read what is asked for in this queue"
_IS_ASKED = "They are asked to approve something in this queue"
_IS_TOLD = "They were told of a request in this queue that they may open, and the bell counts it"
_ONE_REQUEST = "api/od/requests/<uuid:request_id>/"
_BELL = "api/workspaces/<str:slug>/users/notifications/"
_KNOWS_THE_NUMBER = "FR-04.11: they open the item with this number, or learn that there is none"
_PRIVATE_ITEM = "Design 8.1: a Relation field says that there is an item they may not open, and nothing about it"
_COMMANDS = (
    "submit",
    "resubmit",
    "cancel",
    "take",
    "release",
    "assign",
    "priority",
    "status",
    "resolve",
    "confirm",
    "reopen",
)
# (person or "*", method and address) -> why the answer may depend on a project this person cannot open, for example
# counts that a role is meant to see. Markers are never allowed there.
COUNT_ROUTES = {
    ("org_admin_no_other_grant", "GET api/od/grants/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "POST api/od/grants/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "DELETE api/od/grants/<uuid:grant_id>/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "GET api/od/access/explain/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "GET api/workspaces/<str:slug>/members/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "PATCH api/workspaces/<str:slug>/members/<uuid:pk>/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "GET api/od/places/"): "FR-04.8: an org admin knows the name of every project",
    ("org_admin_no_other_grant", "GET api/od/overview/"): "FR-04.8: how many tasks and members every project has",
    ("org_admin_no_other_grant", "GET api/od/settings/meetings/calendly/event-types/"): (
        "Design 11.12: booked meetings may go to any project the person may name, so its name is offered"
    ),
    ("org_admin_no_other_grant", "GET api/od/teams/<uuid:team_id>/usage/"): _USES_OF_A_TEAM,
    ("org_admin_no_other_grant", "DELETE api/od/teams/<uuid:team_id>/"): _USES_OF_A_TEAM,
    **{
        (person, "POST api/od/grants/"): "They may give it, and each new grant has another ID"
        # Who manages its department decides about access in it too (design 6.1).
        for person in ("project_manager", "manager_of_department_a")
    },
    ("requester", "POST api/od/requests/"): _MAY_ASK,
    ("resolver", "POST api/od/requests/"): _MAY_ASK,
    **{
        (person, name): _OPENS_IT
        for person in ("requester", "resolver", "department_manager", "approver", "manager_who_approves")
        for name in (
            "GET api/od/requests/<str:ref>/",
            "PATCH api/od/requests/<str:ref>/",
            f"GET {_ONE_REQUEST}comments/",
            f"POST {_ONE_REQUEST}comments/",
            *(f"POST {_ONE_REQUEST}{command}/" for command in _COMMANDS),
        )
    },
    ("requester", "GET api/od/me/requests/"): _HAS_ASKED,
    **{
        (person, f"GET {_BELL}{end}"): _IS_TOLD
        for person in ("requester", "resolver", "department_manager", "approver")
        for end in ("", "unread/")
    },
    **{
        (person, "POST api/od/items/<str:number>/emergency-access/"): _KNOWS_THE_NUMBER
        for person in ("org_admin_no_other_grant", "emergency_access", "emergency_access_expired")
    },
    ("emergency_access", "GET api/od/items/<str:number>/"): "They may read this item until tomorrow",
    ("emergency_access", "GET api/od/access/explain/"): "And are refused in another way than for one they cannot read",
    ("emergency_access", "POST api/od/made-from/read/"): "FR-04.11: who made that item from a template, not which",
    ("emergency_access", "POST api/od/templates/from/"): "FR-04.11: they may read that item, not save it as a template",
    ("resolver", "GET api/od/me/requests/"): _HAS_ASKED,
    **{
        (person, f"GET api/od/me/{end}/"): _RESOLVES
        # The Manager role resolves too (design 6.5).
        for person in ("resolver", "department_manager", "manager_who_approves")
        for end in ("to-resolve", "work-tabs")
    },
    ("resolver", "GET api/od/tree/"): _RESOLVES,
    ("department_manager", "GET api/od/tree/"): _MANAGES,
    ("manager_who_approves", "GET api/od/tree/"): _MANAGES,
    ("member_of_another_project", "POST api/od/items/values/read/"): _PRIVATE_ITEM,
    ("member_of_another_project", "GET api/od/items/<str:number>/"): _PRIVATE_ITEM,
    ("member_of_another_project", "PUT api/od/items/<uuid:issue_id>/values/"): _PRIVATE_ITEM,
    ("approver", "GET api/od/me/approvals/"): _IS_ASKED,
    ("approver", "GET api/od/me/work-tabs/"): _IS_ASKED,
    ("approver", "POST api/od/approvals/<uuid:assignment_id>/decide/"): _IS_ASKED,
    **{
        (person, "POST api/od/dashboards/preview/"): "Counts only requests this person may open (FR-20.10)"
        for person in ("requester", "resolver", "department_manager", "approver", "manager_who_approves")
    },
    ("*", "GET api/workspaces/<str:slug>/project-identifiers/"): "Two projects cannot have the same identifier",
    ("*", "GET api/assets/v2/static/<uuid:asset_id>/"): _FILE_ID,
    ("*", "GET api/assets/v2/workspaces/<str:slug>/<uuid:asset_id>/"): _FILE_ID,
    ("*", "PATCH api/assets/v2/workspaces/<str:slug>/<uuid:asset_id>/"): _FILE_ID,
    ("*", "DELETE api/assets/v2/workspaces/<str:slug>/<uuid:asset_id>/"): _FILE_ID,
    ("*", "GET api/assets/v2/workspaces/<str:slug>/download/<uuid:asset_id>/"): _FILE_ID,
}

_MANAGES_PEOPLE = "Invites people, changes their managers and reads what they belong to. Nobody else may"
# Method and address of Plane -> what our view lets an org admin do there and other people not.
ORG_ADMIN_ROUTES = {
    "PATCH api/workspaces/<str:slug>/": "Changes the workspace and answers with it, which everybody may read",
    "GET api/workspaces/<str:slug>/members/": _MANAGES_PEOPLE,
    "PATCH api/workspaces/<str:slug>/members/<uuid:pk>/": _MANAGES_PEOPLE,
    "DELETE api/workspaces/<str:slug>/members/<uuid:pk>/": _MANAGES_PEOPLE,
    "GET api/workspaces/<str:slug>/invitations/": _MANAGES_PEOPLE,
    "POST api/workspaces/<str:slug>/invitations/": _MANAGES_PEOPLE,
    "DELETE api/workspaces/<str:slug>/invitations/<uuid:pk>/": _MANAGES_PEOPLE,
}

_UNKNOWN_CYCLE = "Plane fails instead of saying that this project has no such cycle"
# Method and address -> why the server fails there.
BROKEN = {
    "GET api/workspaces/<str:slug>/projects/<uuid:project_id>/archived-cycles/<uuid:pk>/": _UNKNOWN_CYCLE,
    "GET api/workspaces/<str:slug>/projects/<uuid:project_id>/cycles/<uuid:cycle_id>/analytics/": _UNKNOWN_CYCLE,
}


class Call(NamedTuple):
    route: str
    method: str
    side: str
    url: str
    body: str

    @property
    def name(self):
        return f"{self.method} {self.route}"


def swept_routes():
    """Every method and address of the server that may return content."""
    for route, view in all_patterns().items():
        for method in sorted(methods_of(view)):
            decision = decision_for(route, method)
            if decision and decision.returns_data:
                yield route, method, decision


def all_calls(canary):
    """Each call once. An address that names nothing of a side is the same for all of them."""
    seen = set()
    for route, method, _ in swept_routes():
        if f"{method} {route}" in SKIPPED:
            continue
        queries = ["", *(query for end, found in QUERIES.items() if route.endswith(end) for query in found)]
        bodies = [body for key, found in BODIES.items() if _matches(key, method, route) for body in found] or [None]
        for side, other in ((side, canary.ids[other]) for side, others in OTHERS.items() for other in others):
            for ids in _variants(route, canary.ids[side], other):
                address = "/" + re.sub(r"<(?:\w+:)?(\w+)>", lambda match: _value(route, match, ids), route)
                for query in queries:
                    url = f"{address}?{query.format(**vars(ids))}" if query else address
                    for body in bodies:
                        text = json.dumps(_fill(body, ids, other)) if body else ""
                        if (method, url, text) not in seen:
                            seen.add((method, url, text))
                            yield Call(route, method, side, url, text)


def _variants(route, ids, other):
    """The IDs to call an address with. Besides the right ones, those of a page that is private to its author, of the
    requests that are a draft, wait for approval or were sent by a resolver, all requests by their number, the
    assignment of a later step, the type with approval steps, a field that is limited to managers and the file that
    such a field holds, the shared dashboard with its card, the shared templates, and those of the other project's
    content in an address of this project."""
    yield ids
    requests = ("request", "request_draft", "request_waiting", "request_by_resolver")
    numbers = [getattr(ids, f"{name}_number") for name in requests]
    if "<uuid:page_id>" in route:
        yield SimpleNamespace(**{**vars(ids), "page": ids.private_page})
    if "<uuid:request_id>" in route or "<str:ref>" in route:
        for name in requests[1:]:
            yield SimpleNamespace(**{**vars(ids), "request": getattr(ids, name)})
    if "<str:ref>" in route:
        for number in numbers:
            yield SimpleNamespace(**{**vars(ids), "request": number})
    if "<uuid:assignment_id>" in route:
        yield SimpleNamespace(**{**vars(ids), "assignment": ids.later_assignment})
    if "<uuid:type_id>" in route:
        yield SimpleNamespace(**{**vars(ids), "request_type": ids.type_with_steps})
    if "<str:number>" in route:
        for number in numbers:
            yield SimpleNamespace(**{**vars(ids), "item_number": number})
    if "<uuid:field_id>" in route:
        yield SimpleNamespace(**{**vars(ids), "field": ids.limited_field})
    if _names_a_file(route):
        yield SimpleNamespace(**{**vars(ids), "file": ids.limited_file})
    if "<uuid:dashboard_id>" in route:
        yield SimpleNamespace(**{**vars(ids), "dashboard": ids.dashboard_shared, "card": ids.card_shared})
    if "<uuid:template_id>" in route:
        for name in ("template_shared", "template_in_project"):
            yield SimpleNamespace(**{**vars(ids), "template": getattr(ids, name)})
    if "<uuid:project_id>/" in route and "<uuid:" in route.split("<uuid:project_id>/", 1)[1]:
        yield SimpleNamespace(**{**vars(other), "project": ids.project})


def _names_a_file(route):
    if "<uuid:asset_id>" in route:
        return True
    before, found, _ = route.partition("<uuid:pk>")
    return bool(found) and PK.get(before.rstrip("/").rsplit("/", 1)[-1]) == "file"


def _matches(key, method, route):
    wanted, end = key.split(" ", 1)
    return wanted == method and route.endswith(end)


def _value(route, match, ids):
    parameter = match[1]
    if parameter == "slug":
        return SLUG
    for end, names in SPECIAL.items():
        if route.endswith(end) and parameter in names:
            return getattr(ids, names[parameter])
    name = (
        PK.get(route[: match.start()].rstrip("/").rsplit("/", 1)[-1])
        if parameter == "pk"
        else PARAMETERS.get(parameter)
    )
    if name is None:
        raise LookupError(f"Say in calls.py what <{parameter}> is in {route}, or list the address in SKIPPED")
    return getattr(ids, name)


def _fill(value, ids, other):
    if isinstance(value, dict):
        return {_fill(key, ids, other): _fill(inner, ids, other) for key, inner in value.items()}
    if isinstance(value, list):
        return [_fill(inner, ids, other) for inner in value]
    return value.format(other=other, today=timezone.now().date(), **vars(ids)) if isinstance(value, str) else value
