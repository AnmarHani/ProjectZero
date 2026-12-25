# SPDX-License-Identifier: AGPL-3.0-only

import json
import re
from types import SimpleNamespace
from typing import NamedTuple

from django.utils import timezone

from projectzero.org.gate.decisions import decision_for
from projectzero.org.gate.disabled import P, W
from projectzero.org.gate.patterns import all_patterns, methods_of
from projectzero.tests.canary.fixture import SLUG

# Method and address -> why the sweep does not call it.
SKIPPED = {
    "POST api/pz/reports/<uuid:report_id>/again/": "it answers with a new report each time, see test_client_reports.py",
}

# Side -> the sides whose IDs a curious person would send to its addresses.
OTHERS = {"a": "bq", "b": "aq", "q": "a"}
PROJECT_VIEWS = P + "views/"
PROJECT_VIEW = PROJECT_VIEWS + "<uuid:pk>/"
WORKSPACE_VIEW = W + "views/<uuid:pk>/"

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
    "issue-labels": "label",
    "states": "state",
    "views": "view",
    "versions": "page_version",
    "description-versions": "description_version",
    "draft-issues": "draft",
    "<uuid:project_id>": "file",
}
PARAMETERS = {
    "project_id": "project",
    "view_id": "view",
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
    "task_type_id": "task_type",
    "department_id": "department",
    "team_id": "team",
    "label_id": "shared_label",
    "status_id": "status",
    "set_id": "status_set",
    "join_id": "team_join",
    "role_id": "role",
    "grant_id": "grant",
    "type_id": "request_type",
    "request_id": "request",
    "ref": "request",
    "file_id": "request_file",
    "key": "help_article",
    "number": "item_number",
    "field_id": "field",
    "assignment_id": "assignment",
    "dashboard_id": "dashboard",
    "rule_id": "rule",
    "flow_id": "flow",
    "approval_id": "automation_approval",
    "card_id": "card",
    "template_id": "template",
    "version": "template_version",
    "run_id": "template_run",
    "schedule_id": "template_schedule",
    "entry_id": "time_entry",
    "import_id": "task_import",
    "expense_id": "expense",
    "rate_id": "rate",
    "client_id": "client",
    "report_id": "report",
    "meeting_id": "calendar_meeting",
    "action_id": "meeting_action",
    "token_id": "access_token",
    "account_id": "service_account",
    "viewer_id": "person",
    "connection_id": "connection",
    "capability": "capability",
    "form_id": "form",
    "form_key": "form_key",
    "answer_id": "form_answer",
    "picture_id": "form_picture",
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
    **dict.fromkeys(
        (f"api/pz/automation/runs/<uuid:run_id>/{end}" for end in ("", "cancel/", "again/")), {"run_id": "flow_run"}
    ),
    "api/pz/automation/flows/<uuid:flow_id>/versions/<int:number>/restore/": {"number": "flow_version"},
    **dict.fromkeys(
        (f"api/pz/automation/connections/<uuid:connection_id>/{end}" for end in ("", "check/", "sign-in/")),
        {"connection_id": "automation_connection"},
    ),
    "api/pz/projects/overview/views/<uuid:view_id>/": {"view_id": "overview_view"},
    "api/pz/requests/<uuid:request_id>/comments/<uuid:comment_id>/": {"comment_id": "request_comment"},
    "api/pz/forms/<uuid:form_id>/files/<uuid:file_id>/": {"file_id": "form_file"},
    WORKSPACE_VIEW: {"pk": "workspace_view"},
    "api/workspaces/<str:slug>/members/<uuid:pk>/": {"pk": "workspace_membership"},
}

_ITEM = "expand=issue_relation,issue_related,issue_link,issue_attachments,issue_reactions,parent,labels,state"
_GROUPED = "group_by=priority&sub_group_by=state_id"
# Sorted by the field that only managers may see, which must not change what anybody else gets.
_BY_FIELD = "order_by=-customproperty_{limited_field}&" + _GROUPED
# Grouped by that field, and one group of it as the web loads more, which must not change it either.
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
    "api/pz/labels/": ['place={{"organization":true}}', 'place={{"department":"{department}"}}'],
    "api/pz/status-sets/": ['place={{"project":"{project}"}}', 'place={{"department":"{department}"}}'],
    "api/pz/projects/<uuid:project_id>/status-set/preview/": ["set={status_set}"],
    "api/pz/items/team-options/": ["project={project}", "type={request_type}"],
    "api/pz/teams/<uuid:team_id>/usage/": ["roles=1"],
    "api/pz/places/preview/": [
        "kind=project&id={project}&department={department}&folder={place_folder}",
        "kind=project&id={project}&department=",
        "kind=type&id={request_type}&department={department}&folder={place_folder}",
    ],
    "api/pz/views/": ["tab=mine", "tab=shared", "tab=favorites", "q=CANARY", "project={project}"],
    "api/pz/help/": ["q=CANARY", "q=backup"],
    "api/pz/docs/": ["tab=mine", "tab=shared", "tab=favorites", "q=CANARY", "project={project}"],
    "api/pz/docs/<uuid:page_id>/sharing/": ["project={project}"],
    "api/pz/dashboards/": ["tab=all", "tab=mine", "tab=shared", "tab=ready_made"],
    "api/pz/automation/rules/": ["project={project}", "department={department}"],
    "api/pz/automation/options/": ["project={project}", "department={department}"],
    "api/pz/automation/catalogue/": ["project={project}", "department={department}"],
    "api/pz/automation/flows/<uuid:flow_id>/examples/": ["trigger=n1"],
    "api/pz/meetings/calendar/": ["start={calendar_start}&end={calendar_end}"],
    "api/pz/meetings/assigned/": [
        "start={calendar_start}&end={calendar_end}",
        "start={calendar_start}&end={calendar_end}&shared=1",
    ],
    "api/pz/meetings/people/": ["q=member", "calendars=1"],
    "api/pz/requests/<uuid:request_id>/mentions/": ["q=r", "private=1"],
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
    W + "advance-analytics-charts/": ["type=projects&project_ids={project}"],
    "/project-stats/": ["project_ids={project}"],
    "api/pz/time/week/": ["start=2026-11-02"],
    "api/pz/workload/": ["", "by=week&place=project:{project}"],
    "api/pz/workload/people/<uuid:user_id>/": ["from={today}&to={today}"],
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
    "api/pz/grants/": [
        'place={{"project":"{project}"}}',
        'place={{"department":"{department}"}}',
        'place={{"organization":true}}',
    ],
    "api/pz/access/explain/": [
        'person={person}&place={{"project":"{project}"}}',
        'person={person}&place={{"organization":true}}',
        "person={person}&item={issue}",
    ],
    "api/pz/fields/": [
        f"place={{{{{place}}}}}{manage}"
        for place in ('"project":"{project}"', '"department":"{department}"', '"organization":true')
        for manage in ("", "&manage=1")
    ],
    "api/pz/fields/<uuid:field_id>/": ["confirm=1"],
    "api/pz/forms/<uuid:form_id>/answers/": ["q=CANARY", "question=words"],
    "api/pz/audit/": _AUDIT,
    "api/pz/templates/": ["project={project}", "origin=shared", "q=CANARY"],
    "api/pz/templates/<uuid:template_id>/": ["version=1"],
    "api/pz/templates/from/": ["preview=1"],
    "api/pz/template-schedules/": ["project={project}"],
    "api/pz/audit/export/": _AUDIT,
    "cards/<uuid:card_id>/data.csv/": ['filters={{"customproperty_{limited_field}__icontains":"CANARY"}}'],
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
_MEETING = {"title": "Calendar check", "starts_at": "{calendar_start}", "ends_at": "{calendar_end}"}
# Method and end of an address -> bodies. `other` is one of `OTHERS`.
BODIES = {
    "PUT api/pz/items/<uuid:issue_id>/team/": [{"team": "{team}"}, {"team": None}],
    "POST api/pz/automation/flows/": [
        {"place": {"project": "{project}"}},
        {"place": {"department": "{department}"}},
        {"place": {"organization": True}},
    ],
    "PATCH api/pz/automation/flows/<uuid:flow_id>/": [{"updated_at": "{flow_seen}"}],
    "POST api/pz/automation/flows/<uuid:flow_id>/publish/": [{"updated_at": "{flow_seen}"}],
    "POST api/pz/automation/flows/<uuid:flow_id>/versions/<int:number>/restore/": [{"updated_at": "{flow_seen}"}],
    "POST api/pz/automation/flows/<uuid:flow_id>/test/": [
        {"updated_at": "{flow_seen}", "trigger": "n1", "item": "{issue}"},
        {"updated_at": "{flow_seen}", "trigger": "n1", "item": "{other.issue}"},
        {"updated_at": "{flow_seen}", "trigger": "n1", "item": "{request}"},
    ],
    "POST api/pz/automation/approvals/<uuid:approval_id>/": [{"approve": True}],
    "POST api/pz/automation/connections/": [
        {"kind": "google", "name": "x", "place": place}
        for place in ({"person": True}, {"department": "{department}"}, {"organization": True})
    ],
    "PATCH api/pz/automation/connections/<uuid:connection_id>/": [{"updated_at": "{automation_connection_seen}"}],
    "POST api/pz/join/start/": [{"token": "unknown-link"}],
    "POST api/pz/join/": [{"token": "unknown-link"}],
    f"POST {P}user-favorite-views/": [{"view": "{view}"}],
    "POST api/pz/dashboards/<uuid:dashboard_id>/copy/": [{"name": {"en": "Canary copy"}}],
    "POST /issue-relation/": [{"relation_type": "blocking", "issues": ["{other.issue}"]}],
    "POST /sub-issues/": [{"sub_issue_ids": ["{other.issue}"]}],
    "POST /export/": [{"date": "{today}"}],
    "POST api/pz/ai/assistant/ask": [{"text": "How do I send a request?", "where": {"project": "{other.project}"}}],
    "POST api/pz/org/owner/transfer/": [{"user_id": "{other.person}", "confirm": True}],
    "POST api/pz/grants/": [
        {"role": "{role}", "audience": [{"kind": "team", "id": "{other.team}"}], "place": {"project": "{project}"}}
    ],
    "PATCH api/pz/roles/<uuid:role_id>/": [{"tier": 5}],
    "POST api/pz/folders/": [{"name": {"en": "root folder"}}],
    "POST api/pz/timeline/": [{"action": "read", "ids": ["{issue}", "{other.issue}"]}],
    "POST api/pz/departments/<uuid:department_id>/folders/": [{"name": {"en": "x"}}],
    "PATCH api/pz/folders/<uuid:folder_id>/": [{"name": {"en": "x"}}],
    "PUT api/pz/departments/<uuid:department_id>/home/": [
        {"about": {"en": "x"}, "links": [], "pins": ["{page}", "{private_page}"]},
        {"about": {"en": "x"}, "links": [], "pins": ["{other.page}"]},
    ],
    "PUT api/pz/places/": [
        {"kind": "project", "id": "{project}", "department": "{department}", "folder": "{place_folder}"},
        {"kind": "project", "id": "{other.project}", "department": "{department}"},
        {"kind": "type", "id": "{request_type}", "department": "{department}", "before": "{place_folder}"},
        {"kind": "folder", "id": "{place_folder}", "department": "{department}", "before": "{project}"},
    ],
    "PATCH api/pz/teams/<uuid:team_id>/": [{"department": "{other.department}"}],
    "PATCH api/pz/teams/<uuid:team_id>/members/": [{"person": "{person}", "is_lead": True}],
    "PUT api/pz/me/leave/": [
        {"starts_on": "{today}", "ends_on": "{today}"},
        {"starts_on": "{today}", "ends_on": "{today}", "stand_in": "{person}"},
    ],
    "PUT api/pz/people/<uuid:user_id>/leave/": [{"starts_on": "{today}", "ends_on": "{today}"}],
    "PATCH api/pz/request-types/<uuid:type_id>/": [{"admins_can_read": True}],
    "POST api/pz/request-types/<uuid:type_id>/copy/": [{"name": {"en": "x", "ar": ""}, "department": "{department}"}],
    "POST api/pz/items/<str:number>/emergency-access/": [{"reason": "x"}],
    "PUT api/pz/departments/<uuid:department_id>/request-statuses/": [{"statuses": []}],
    "POST api/pz/requests/<str:ref>/ask-to-delete/": [{"reason": "x"}],
    "POST api/pz/requests/": [{"type": "{request_type}", "title": "x"}],
    "PATCH api/pz/requests/<str:ref>/": [{"title": "x"}],
    "POST api/pz/requests/<uuid:request_id>/give-to-team/": [{"team": None}],
    "POST api/pz/requests/<uuid:request_id>/assign/": [{"resolver": None}],
    "POST api/pz/requests/<uuid:request_id>/priority/": [{"priority": "high"}],
    "POST api/pz/requests/<uuid:request_id>/status/": [{"status": "resolved"}],
    "POST api/pz/requests/<uuid:request_id>/comments/": [
        {"body": "x", "private": False},
        {"body": "x", "private": True},
    ],
    "PATCH api/pz/requests/<uuid:request_id>/comments/<uuid:comment_id>/": [{"body": "x"}],
    "POST api/pz/requests/<uuid:request_id>/files/": [
        {"name": "x.pdf", "size": 5},
        {"name": "x.pdf", "size": 5, "comment": True},
        {"name": "x.pdf", "size": 5, "field_id": "{field}"},
    ],
    "POST api/pz/projects/<uuid:project_id>/task-types/": [{"name_en": "x", "name_ar": "", "is_milestone": False}],
    "PUT api/pz/projects/<uuid:project_id>/task-types/<uuid:task_type_id>/": [
        {"name_en": "x", "name_ar": "", "is_milestone": True}
    ],
    "PUT api/pz/projects/<uuid:project_id>/items/<uuid:issue_id>/task-type/": [
        {"type_id": "{task_type}"},
        {"type_id": "{other.task_type}"},
        {"type_id": None},
    ],
    # Not enough for a new field: that would have another ID each time.
    "POST api/pz/fields/": [{"scope": {"project": "{project}"}}],
    "PATCH api/pz/fields/<uuid:field_id>/": [{"required": True}],
    "POST api/pz/items/values/read/": [{"ids": ["{issue}", "{other.issue}"]}],
    "PUT api/pz/items/<uuid:issue_id>/values/": [{"{field}": "x"}, {"{limited_field}": "x"}, {}],
    "PUT api/pz/meetings/<uuid:meeting_id>/notes/": [
        {"description": "Review", "agenda": "Budget", "outcomes": "", "actions": [], "revision": 0}
    ],
    "POST api/pz/meetings/<uuid:meeting_id>/notes/actions/<uuid:action_id>/task/": [
        {"project_id": "{project}", "title": "Follow up"}
    ],
    "POST api/pz/meetings/read/": [{"ids": ["{issue}", "{other.issue}"]}],
    "POST api/pz/meetings/ended/<uuid:issue_id>/": [{"answer": "later"}],
    "POST api/pz/meetings/calendar/": [_MEETING | {"id": "{new_calendar_meeting}"}],
    "PUT api/pz/meetings/calendar/<uuid:meeting_id>/": [_MEETING | {"id": "{calendar_meeting}"}],
    "PUT api/pz/meetings/calendly/": [{"token": ""}],
    # Without a name, so that only the preview saves nothing and answers.
    "PUT api/pz/templates/<uuid:template_id>/hidden/": [{"hidden": False}],
    "PATCH api/pz/template-schedules/<uuid:schedule_id>/": [{"state": "paused"}, {"ahead_days": 1}],
    "POST api/pz/template-schedules/preview/": [
        {
            "template": "{template}",
            "project": "{project}",
            "repeat": {"unit": "day"},
            "values": {"who": {"value": "x"}},
        },
        {"work_item": "{issue}", "project": "{project}", "repeat": {"unit": "week"}},
    ],
    "POST api/pz/template-schedules/": [
        {
            "template": "{template}",
            "project": "{project}",
            "repeat": {"unit": "day"},
            "values": {"who": {"value": "x"}},
        }
    ],
    "POST api/pz/templates/from/": [
        {"source": {"kind": "work_item", "id": "{issue}"}, "people_as_variables": True, "name": {"en": ""}},
        {"source": {"kind": "cycle", "id": "{cycle}"}, "name": {"en": ""}},
        {"source": {"kind": "project", "id": "{project}"}, "people_as_variables": True, "name": {"en": ""}},
    ],
    "POST api/pz/made-from/read/": [
        {
            "work_items": ["{issue}", "{other.issue}"],
            "cycles": ["{cycle}", "{other.cycle}"],
            "projects": ["{project}", "{other.project}"],
        }
    ],
    # CSV, so that the texts can be read: an Excel file is zipped.
    "POST api/pz/exports/work-items/": [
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
    "PUT api/pz/items/<uuid:issue_id>/meeting/": [
        {"starts_at": "2027-01-10T09:00:00Z", "ends_at": "2027-01-10T10:00:00Z", "people": [{"name": "x"}]}
    ],
    "POST api/pz/items/effort/read/": [{"ids": ["{issue}", "{other.issue}", "{request}"]}],
    "PUT api/pz/items/<uuid:issue_id>/effort/": [{"minutes": 90}, {"minutes": None}],
    "PUT api/pz/workload/items/<uuid:issue_id>/": [
        {
            "assignee_ids": ["{person}"],
            "start_date": None,
            "target_date": "{today}",
            "previous": {"assignee_ids": [], "start_date": None, "target_date": None},
        }
    ],
    "PUT api/pz/people/<uuid:user_id>/hours/": [{"hours_per_week": 20, "starts_on": "{today}"}],
    "PUT api/pz/departments/<uuid:department_id>/rate/": [{"amount": "100", "currency": "SAR"}],
    "PUT api/pz/departments/<uuid:department_id>/working-days/": [{"own": True, "working_days": [0, 1, 2, 3, 6]}],
    "POST api/pz/items/<uuid:issue_id>/time/": [{"entry_date": "{today}", "minutes": 15, "note": "x"}],
    "POST api/pz/time/timer/pause/": [{"entry_id": "{time_entry}"}],
    "POST api/pz/time/timer/resume/": [{"entry_id": "{time_entry}"}],
    "POST api/pz/time/timer/stop/": [{"entry_id": "{time_entry}"}],
    "PUT api/pz/projects/<uuid:project_id>/budget/": [{"amount": "300", "currency": "SAR"}],
    "PUT api/pz/projects/<uuid:project_id>/budget/expenses/<uuid:expense_id>/": [
        {"amount": "30", "currency": "SAR", "spent_on": "{today}"}
    ],
    "PUT api/pz/projects/<uuid:project_id>/budget/rates/<uuid:rate_id>/": [
        {"amount": "80", "currency": "SAR", "starts_on": "{today}", "user_id": "{person}"}
    ],
    # Invalid amounts keep POST from returning a new identifier on every comparison.
    "POST api/pz/projects/<uuid:project_id>/budget/expenses/": [
        {"amount": "-1", "currency": "SAR", "spent_on": "{today}"}
    ],
    "POST api/pz/projects/<uuid:project_id>/budget/rates/": [
        {"amount": "-1", "currency": "SAR", "starts_on": "{today}", "user_id": "{other.person}"}
    ],
    # The preview is the whole report. An unknown kind keeps POST from making a new one on every comparison.
    "POST api/pz/projects/<uuid:project_id>/reports/": [{"kind": "x"}],
    "POST api/pz/projects/<uuid:project_id>/reports/preview/": [
        {
            "kind": "progress",
            "title": "x",
            "locale": "en",
            "sections": ["status", "done", "next", "risks", "milestones", "cards", "budget"],
            "cards": ["{card}"],
            "people": True,
            "estimates": True,
            "money": money,
        }
        for money in (False, True)
    ]
    + [{"kind": "plan", "title": "x", "locale": "en", "sections": ["summary", "milestones", "timeline", "tasks"]}],
    "PUT api/pz/projects/<uuid:project_id>/health/": [{"status": "late", "reason": "x"}, {"status": None}],
    "POST api/pz/projects/overview/export/": [{"projects": ["{project}"], "format": "csv"}],
    "PATCH api/pz/time/entries/<uuid:entry_id>/": [{"minutes": 45, "note": "x"}],
    "PUT api/pz/projects/<uuid:project_id>/time/lock/": [{"locked_until": "{today}"}, {"locked_until": None}],
    "POST api/pz/approvals/<uuid:assignment_id>/decide/": [
        {"decision": "approve"},
        {"decision": "send_back", "comment": "x"},
    ],
    "POST api/pz/dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data/": [
        {"filters": {}},
        {"filters": {"customproperty_{limited_field}__icontains": "CANARY"}},
    ],
    "POST api/pz/dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/items/": [
        {"filters": {}, "group": None, "cursor": 0, "per_page": 50},
    ],
    # Nothing that makes a form, which would have another ID each time.
    "POST api/pz/forms/": [{"example": "unknown"}],
    "POST api/pz/forms/<uuid:form_id>/answers/export/": [{"format": "csv"}],
    "PATCH api/pz/forms/<uuid:form_id>/": [{"settings": {"most": 10}}],
    "POST api/pz/f/<str:form_key>/answers/": [{"version": 1, "values": {"words": "x"}, "keeps": "name"}],
    "POST api/pz/dashboards/ai-draft/": [{"prompt": "Counts by state", "mode": "dashboard"}],
    "PUT api/pz/docs/<uuid:page_id>/sharing/": [
        {"sharing": "private"},
        {"sharing": "project"},
        {"sharing": "audience", "audience": [{"kind": "person", "id": "{person}"}]},
    ],
    "POST api/pz/dashboards/preview/": [
        {"kind": "number", "spec": {"source": "pending_approvals", "measures": [{"fn": "count"}]}, "filters": {}},
        {"kind": "number", "spec": {"source": "meetings", "measures": [{"fn": "count"}]}, "filters": {}},
        {"kind": "task_list", "spec": {"source": "work_items", "limit": 50}, "filters": {}},
        {"kind": "task_list", "spec": {"source": "requests", "limit": 50}, "filters": {}},
        {"kind": "calendar", "spec": {"source": "work_items", "date_key": "created_at"}, "filters": {}},
        {"kind": "goal", "spec": {"source": "work_items", "measures": [{"fn": "count"}], "target": 8}, "filters": {}},
        {
            "kind": "timeline",
            "spec": {"source": "work_items", "show": "tasks", "weeks": 52, "limit": 50},
            "filters": {},
        },
        {"kind": "timeline", "spec": {"source": "work_items", "show": "projects", "weeks": 52}, "filters": {}},
        {
            "kind": "workload",
            "spec": {"source": "work_items", "measures": [{"fn": "count"}], "weeks": 12},
            "filters": {},
        },
        {
            "kind": "workload",
            "spec": {"source": "time_entries", "measures": [{"fn": "sum", "key": "logged_hours"}], "weeks": 12},
            "filters": {},
        },
        {
            "kind": "number",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "count"}],
                "compare": {"date_key": "created_at", "days": 30},
            },
            "filters": {},
        },
        {
            "kind": "bar",
            "spec": {
                "source": "time_entries",
                "measures": [{"fn": "sum", "key": "logged_hours"}, {"fn": "count"}],
                "group_by": {"key": "user_id"},
            },
            "filters": {},
        },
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
_HAS_CLIENTS = "Whoever manages clients sees that one still has projects, because that keeps it from deletion"
_MANAGES = "They read what is asked for in this queue"
_IS_ASKED = "They are asked to approve something in this queue"
_IS_TOLD = "They were told of a request in this queue that they may open, and the bell counts it"
_SETS_UP = "The statuses are those of requests to the department that they manage"
_MAY_LOG_TIME = "They may log time on a request in this queue"
_OTHER_WORK = "Hours in a closed project count in a person's day as other work: a number, without what or where"
_IS_SHARED = "The requester shared one request with the org admins"
_ONE_REQUEST = "api/pz/requests/<uuid:request_id>/"
_BELL = "api/workspaces/<str:slug>/users/notifications/"
_KNOWS_THE_NUMBER = "they open the item with this number, or learn that there is none"
_PRIVATE_ITEM = "Design 8.1: a Relation field says that there is an item they may not open, and nothing about it"
_COMMANDS = (
    "submit",
    "resubmit",
    "cancel",
    "ask-again",
    "give-to-team",
    "join",
    "leave",
    "take",
    "release",
    "assign",
    "priority",
    "status",
    "resolve",
    "confirm",
    "reopen",
    "rating",
    "share",
    "unshare",
    "link-task",
    "unlink-task",
)
# (person or "*", method and address) -> why the answer may depend on a project this person cannot open, for example
# counts that a role is meant to see. Markers are never allowed there.
COUNT_ROUTES = {
    ("org_admin_no_other_grant", "GET api/pz/grants/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "POST api/pz/grants/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "DELETE api/pz/grants/<uuid:grant_id>/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "GET api/pz/access/explain/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "GET api/workspaces/<str:slug>/members/"): _WHO_HAS_ACCESS,
    ("org_admin_no_other_grant", "PATCH api/workspaces/<str:slug>/members/<uuid:pk>/"): _WHO_HAS_ACCESS,
    **{
        # The roles of a service account, each with its place. The name of one that the reader may not know is left out.
        ("org_admin_no_other_grant", f"{method} api/pz/service-accounts/<uuid:account_id>/{end}"): _WHO_HAS_ACCESS
        for method, end in (("GET", ""), ("PATCH", ""), ("POST", "pause/"), ("POST", "resume/"), ("DELETE", "picture/"))
    },
    ("org_admin_no_other_grant", "GET api/pz/places/"): "an org admin knows the name of every project",
    ("org_admin_no_other_grant", "GET api/pz/overview/"): (
        "how many tasks and members every project has, and how many requests every type"
    ),
    ("org_admin_no_other_grant", "GET api/pz/settings/meetings/calendly/event-types/"): (
        "Design 11.12: booked meetings may go to any project the person may name, so its name is offered"
    ),
    ("org_admin_no_other_grant", "GET api/pz/teams/<uuid:team_id>/usage/"): _USES_OF_A_TEAM,
    ("org_admin_no_other_grant", "DELETE api/pz/teams/<uuid:team_id>/"): _USES_OF_A_TEAM,
    **{
        ("org_admin_no_other_grant", f"{call[0]} api/pz/clients/<uuid:client_id>/{''.join(call[1:])}"): _HAS_CLIENTS
        for call in (("GET",), ("PATCH",), ("DELETE",), ("POST", "archive/"), ("POST", "restore/"), ("DELETE", "logo/"))
    },
    **{
        (person, "POST api/pz/grants/"): "They may give it, and each new grant has another ID"
        # Who manages its department decides about access in it too.
        for person in ("project_manager", "manager_of_department_a")
    },
    ("requester", "POST api/pz/requests/"): _MAY_ASK,
    ("resolver", "POST api/pz/requests/"): _MAY_ASK,
    **{
        (person, name): _OPENS_IT
        for person in (
            "requester",
            "resolver",
            "department_manager",
            "approver",
            "stand_in",
            "manager_who_approves",
            "org_admin_no_other_grant",
        )
        for name in (
            "GET api/pz/requests/<str:ref>/",
            "PATCH api/pz/requests/<str:ref>/",
            f"GET {_ONE_REQUEST}comments/",
            f"POST {_ONE_REQUEST}comments/",
            *(f"{method} {_ONE_REQUEST}comments/<uuid:comment_id>/" for method in ("PATCH", "DELETE")),
            f"GET {_ONE_REQUEST}mentions/",
            f"GET {_ONE_REQUEST}activity/",
            f"POST {_ONE_REQUEST}files/",
            *(f"{method} {_ONE_REQUEST}files/<uuid:file_id>/" for method in ("GET", "DELETE")),
            *(f"{method} {_ONE_REQUEST}deletion/" for method in ("POST", "DELETE")),
            *(f"POST {_ONE_REQUEST}{command}/" for command in _COMMANDS),
        )
    },
    **{
        (person, f"POST {_ONE_REQUEST}files/<uuid:file_id>/"): _OPENS_IT
        for person in ("requester", "resolver", "department_manager")
    },
    ("requester", "GET api/pz/me/requests/"): _HAS_ASKED,
    **{
        (person, f"GET {_BELL}{end}"): _IS_TOLD
        for person in (
            "requester",
            "resolver",
            "department_manager",
            "approver",
            "stand_in",
            "manager_who_approves",
            "org_admin_no_other_grant",
        )
        for end in ("", "unread/")
    },
    **{
        (person, f"{method} api/pz/departments/<uuid:department_id>/request-statuses/"): _SETS_UP
        for person in ("department_manager", "manager_who_approves")
        for method in ("GET", "PUT")
    },
    **{
        (person, "GET api/pz/time/timer/"): _MAY_LOG_TIME
        for person in ("resolver", "department_manager", "manager_who_approves")
    },
    ("org_admin_no_other_grant", "GET api/pz/workload/"): _OTHER_WORK,
    ("org_admin_no_other_grant", "GET api/pz/workload/people/<uuid:user_id>/"): _OTHER_WORK,
    **{
        (person, "POST api/pz/items/<str:number>/emergency-access/"): _KNOWS_THE_NUMBER
        for person in ("org_admin_no_other_grant", "emergency_access", "emergency_access_expired")
    },
    ("org_admin_no_other_grant", "POST api/pz/requests/<str:ref>/ask-to-delete/"): (
        "They ask for the deletion of the request with this number, or learn that there is none"
    ),
    ("emergency_access", "GET api/pz/items/<str:number>/"): "They may read this item until tomorrow",
    ("emergency_access", "GET api/pz/access/explain/"): "And are refused in another way than for one they cannot read",
    ("emergency_access", "POST api/pz/made-from/read/"): "who made that item from a template, not which",
    ("emergency_access", "POST api/pz/templates/from/"): "they may read that item, not save it as a template",
    ("resolver", "GET api/pz/me/requests/"): _HAS_ASKED,
    **{
        (person, f"GET api/pz/me/{end}/"): _RESOLVES
        # The Manager role resolves too.
        for person in ("resolver", "department_manager", "manager_who_approves")
        for end in ("to-resolve", "work-tabs", "requests-overview")
    },
    **{
        (person, "GET api/pz/departments/<uuid:department_id>/requests/"): _RESOLVES
        for person in ("resolver", "department_manager", "manager_who_approves")
    },
    **{
        (person, name): _IS_ASKED
        for person in ("approver", "stand_in")
        for name in (
            "GET api/pz/departments/<uuid:department_id>/requests/",
            "GET api/pz/me/approvals/",
            "GET api/pz/me/work-tabs/",
            "POST api/pz/approvals/<uuid:assignment_id>/decide/",
        )
    },
    ("resolver", "GET api/pz/tree/"): _RESOLVES,
    ("department_manager", "GET api/pz/tree/"): _MANAGES,
    ("manager_who_approves", "GET api/pz/tree/"): _MANAGES,
    ("member_of_another_project", "POST api/pz/items/values/read/"): _PRIVATE_ITEM,
    ("member_of_another_project", "GET api/pz/items/<str:number>/"): _PRIVATE_ITEM,
    ("member_of_another_project", "PUT api/pz/items/<uuid:issue_id>/values/"): _PRIVATE_ITEM,
    **{
        (person, "POST api/pz/dashboards/preview/"): "Counts only requests this person may open"
        for person in ("requester", "resolver", "department_manager", "approver", "stand_in", "manager_who_approves")
    },
    ("org_admin_no_other_grant", "GET api/pz/departments/<uuid:department_id>/requests/"): _IS_SHARED,
    ("org_admin_no_other_grant", "POST api/pz/dashboards/preview/"): _IS_SHARED,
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
    **dict.fromkeys((f"GET {_BELL}", f"GET {_BELL}unread/"), "Hears of the request that was shared with org admins"),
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
                    url = f"{address}?{query.format(today=timezone.now().date(), **vars(ids))}" if query else address
                    for body in bodies:
                        text = json.dumps(_fill(body, ids, other)) if body else ""
                        if (method, url, text) not in seen:
                            seen.add((method, url, text))
                            yield Call(route, method, side, url, text)


def _variants(route, ids, other):
    """The IDs to call an address with. Besides the right ones, those of a page that is private to its author, of the
    requests that are a draft, wait for approval or were sent by a resolver, every file and comment of a request, also
    in the address of another request, all requests by their number, the assignment of a later step, the type with
    approval steps, the connection of a department, a field that is limited to managers and the file that such a field
    holds, the shared dashboard with its card, the shared templates, the private and team-shared views, and those of the
    other project's content in an address of this project."""
    yield ids
    requests = ("request", "request_draft", "request_waiting", "request_by_resolver")
    numbers = [getattr(ids, f"{name}_number") for name in requests]
    if "<uuid:page_id>" in route:
        yield SimpleNamespace(**{**vars(ids), "page": ids.private_page})
    if "<uuid:request_id>" in route or "<str:ref>" in route:
        for name in requests[1:]:
            yield SimpleNamespace(**{**vars(ids), "request": getattr(ids, name)})
    if "<uuid:file_id>" in route or "requests/<uuid:request_id>/comments/<uuid:comment_id>" in route:
        for part in ids.request_parts:
            yield SimpleNamespace(**{**vars(ids), **part})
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
    if "<uuid:rule_id>" in route:
        yield SimpleNamespace(**{**vars(ids), "rule": ids.department_rule})
    if "automation/connections/<uuid:connection_id>" in route:
        id, seen = ids.department_connection
        yield SimpleNamespace(**{**vars(ids), "automation_connection": id, "automation_connection_seen": seen})
    if "<uuid:template_id>" in route:
        for name in ("template_shared", "template_in_project"):
            yield SimpleNamespace(**{**vars(ids), "template": getattr(ids, name)})
    if route in (
        PROJECT_VIEW,
        WORKSPACE_VIEW,
        P + "user-favorite-views/",
        P + "user-favorite-views/<uuid:view_id>/",
        "api/pz/exports/work-items/",
    ):
        key = "workspace_view" if route == WORKSPACE_VIEW else "view"
        for view in getattr(ids, "saved_views", {}).values():
            yield SimpleNamespace(**{**vars(ids), key: view})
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
