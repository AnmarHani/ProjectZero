# SPDX-License-Identifier: AGPL-3.0-only

"""Every address of the server, with what it is for a program: a row below, or a reason in `LEFT_OUT`.

A token opens the addresses of the rows and nothing else, whatever its person may do in the app. The key is the
pattern as Django reports it, `request.resolver_match.route`, so no way of writing a path leads around a row. A test
asks that every open address and method of the server stands in exactly one of the two.

A row holds the methods. `GET` reads and the others change, which decides whether "read" is enough for the areas.

    GET*   also with a token that is limited to chosen places
    POST?  only reads: what it is asked is too long for an address

Mark a method with `*` only after reading its view: nothing from outside the places may be in the answer, not through
a parameter, a count or an ID in the body, and a change may not reach a thing outside. When in doubt, leave it out.
"""

import re
from typing import NamedTuple

from projectzero.core.by_token import READ, WRITE
from projectzero.org.gate.disabled import P, W

PREFIX = "api/v1/"
PZ = "api/pz/"
# For agents. Each call of their tools passes the gate again, with the row of its own address.
MCP = "api/mcp/"
FILES = "api/assets/v2/workspaces/<str:slug>/"
ITEM = P + "issues/<uuid:issue_id>/"


class Row(NamedTuple):
    route: str
    method: str
    # The pattern of the address for programs, without the prefix and the last slash.
    public: str
    areas: tuple
    level: str
    limited: bool


# (areas, what the patterns begin with, {the rest of the pattern: methods})
_TABLE = [
    # Who the token belongs to, and what it may do. Every token may know that.
    ((), PZ, {"me/": "GET*"}),
    ((), "api/", {"timezones/": "GET*"}),
    ((), PZ, {"api-reference/": "GET*"}),
    # Work items and projects
    (
        ("work",),
        W,
        {
            "projects/": "GET POST",
            "projects/details/": "GET",
            "projects/<uuid:pk>/": "GET* PATCH DELETE",
            "project-identifiers/": "GET",
            "project-stats/": "GET",
            "work-items/<str:project_identifier>-<str:issue_identifier>/": "GET*",
            "issues/": "GET",
            "views/": "GET POST",
            "views/<uuid:pk>/": "GET PUT PATCH DELETE",
            "states/": "GET",
            "labels/": "GET",
            "cycles/": "GET",
            "modules/": "GET",
            "estimates/": "GET",
            "draft-issues/": "GET POST",
            "draft-issues/<uuid:pk>/": "PATCH DELETE",
            "draft-to-issue/<uuid:draft_id>/": "POST",
            "search/": "GET",
            "entity-search/": "GET",
            "advance-analytics/": "GET",
            "advance-analytics-stats/": "GET",
            "advance-analytics-charts/": "GET",
            "user-activity/<uuid:user_id>/": "GET",
            "user-issues/<uuid:user_id>/": "GET",
            "user-profile/<uuid:user_id>/": "GET",
            "user-stats/<uuid:user_id>/": "GET",
        },
    ),
    (
        ("work",),
        P,
        {
            "archive/": "POST DELETE",
            "members/": "GET*",
            "members/<uuid:pk>/": "GET",
            "project-members/me/": "GET*",
            "issues/": "GET* POST*",
            "issues/list/": "GET*",
            "issues-detail/": "GET*",
            "issues/<uuid:pk>/": "GET* PATCH* DELETE*",
            "issues/<uuid:pk>/archive/": "GET* POST* DELETE*",
            "archived-issues/": "GET*",
            "deleted-issues/": "GET*",
            "bulk-archive-issues/": "POST",
            "bulk-delete-issues/": "DELETE*",
            "issue-dates/": "POST*",
            "search-issues/": "GET",
            "work-items/<uuid:work_item_id>/description-versions/": "GET*",
            "work-items/<uuid:work_item_id>/description-versions/<uuid:pk>/": "GET*",
            "comments/<uuid:comment_id>/reactions/": "GET* POST*",
            "comments/<uuid:comment_id>/reactions/<str:reaction_code>/": "DELETE*",
            "states/": "GET* POST",
            "states/<uuid:pk>/": "GET* PATCH DELETE",
            "states/<uuid:pk>/mark-default/": "POST",
            "issue-labels/": "GET* POST*",
            "issue-labels/<uuid:pk>/": "PATCH* DELETE*",
            "estimates/": "GET* POST",
            "estimates/<uuid:estimate_id>/": "GET* PATCH DELETE",
            "estimates/<uuid:estimate_id>/estimate-points/": "POST",
            "estimates/<uuid:estimate_id>/estimate-points/<estimate_point_id>/": "PATCH DELETE",
            "views/": "GET* POST",
            "views/<uuid:pk>/": "GET* PUT PATCH DELETE",
            "cycles/": "GET* POST*",
            "cycles/date-check/": "POST*?",
            "cycles/<uuid:pk>/": "GET* PATCH* DELETE*",
            "cycles/<uuid:cycle_id>/analytics/": "GET*",
            "cycles/<uuid:cycle_id>/progress/": "GET*",
            "cycles/<uuid:cycle_id>/archive/": "POST DELETE",
            "cycles/<uuid:cycle_id>/cycle-issues/": "GET* POST*",
            "cycles/<uuid:cycle_id>/cycle-issues/<uuid:issue_id>/": "DELETE*",
            "cycles/<uuid:cycle_id>/transfer-issues/": "POST*",
            "archived-cycles/": "GET",
            "archived-cycles/<uuid:pk>/": "GET",
            "modules/": "GET* POST*",
            "modules/<uuid:pk>/": "GET* PATCH* DELETE*",
            "modules/<uuid:module_id>/archive/": "POST DELETE",
            "modules/<uuid:module_id>/issues/": "GET* POST*",
            "modules/<uuid:module_id>/issues/<uuid:issue_id>/": "DELETE*",
            "modules/<uuid:module_id>/module-links/": "POST*",
            "modules/<uuid:module_id>/module-links/<uuid:pk>/": "PATCH* DELETE*",
            "archived-modules/": "GET",
            "archived-modules/<uuid:pk>/": "GET",
            "inbox-issues/": "GET POST",
            "inbox-issues/<uuid:pk>/": "GET PATCH DELETE",
            "intake-state/": "GET*",
            "intake-work-items/<uuid:work_item_id>/description-versions/": "GET",
            "intake-work-items/<uuid:work_item_id>/description-versions/<uuid:pk>/": "GET",
            "advance-analytics/": "GET",
            "advance-analytics-stats/": "GET",
            "advance-analytics-charts/": "GET",
        },
    ),
    (
        ("work",),
        ITEM,
        {
            "history/": "GET*",
            "meta/": "GET*",
            "comments/": "POST*",
            "comments/<uuid:pk>/": "PATCH* DELETE*",
            "issue-links/": "GET* POST*",
            "issue-links/<uuid:pk>/": "PATCH* DELETE*",
            "issue-relation/": "GET* POST*",
            "remove-relation/": "POST*",
            "sub-issues/": "GET* POST*",
            "modules/": "POST*",
            "reactions/": "GET* POST*",
            "reactions/<str:reaction_code>/": "DELETE*",
            "subscribe/": "GET* POST* DELETE*",
        },
    ),
    (
        ("work",),
        PZ,
        {
            "tree/": "GET*",
            "views/": "GET",
            # Its `action` can also change dates and what waits for what.
            "timeline/": "POST",
            "folders/": "POST",
            "folders/<uuid:folder_id>/": "GET PATCH DELETE",
            "departments/<uuid:department_id>/folders/": "POST",
            "projects/<uuid:project_id>/kind/": "PUT",
            "projects/<uuid:project_id>/health/": "PUT",
            "projects/<uuid:project_id>/status-set/": "GET PUT",
            "projects/<uuid:project_id>/status-set/preview/": "GET",
            "projects/<uuid:project_id>/task-types/": "GET* POST PUT",
            "projects/<uuid:project_id>/task-types/<uuid:task_type_id>/": "PUT",
            "projects/<uuid:project_id>/items/<uuid:issue_id>/task-type/": "GET* PUT*",
            "projects/overview/": "GET",
            "projects/overview/export/": "POST?",
            "projects/overview/views/": "POST",
            "projects/overview/views/<uuid:view_id>/": "DELETE",
            "items/values/read/": "POST*?",
            "items/<uuid:issue_id>/values/": "PUT*",
            "items/effort/read/": "POST*?",
            "items/<uuid:issue_id>/effort/": "PUT*",
            "items/team-options/": "GET",
            "items/<uuid:issue_id>/team/": "GET* PUT",
            "items/<uuid:issue_id>/team/join/": "POST",
            "items/<uuid:issue_id>/team/leave/": "POST",
            "items/<uuid:issue_id>/team/take/": "POST",
            "fields/": "GET",
            "labels/": "GET",
            "status-sets/": "GET",
            # Who made the work, when it was no person.
            "service-accounts/names/": "GET*",
            "formulas/check/": "POST?",
            "formulas/functions/": "GET",
        },
    ),
    (("work", "requests"), PZ, {"me/team-work/": "GET"}),
    # Docs
    (
        ("docs",),
        P,
        {
            "pages/": "GET* POST*",
            # The body may open the doc to all its projects, and there may be others than those of the token.
            "pages/<uuid:page_id>/": "GET* PATCH DELETE",
            "pages/<uuid:page_id>/description/": "PATCH*",
            "pages/<uuid:page_id>/access/": "POST",
            "pages/<uuid:page_id>/archive/": "POST DELETE",
            "pages/<uuid:page_id>/duplicate/": "POST",
            "pages/<uuid:page_id>/lock/": "POST DELETE",
            "pages/<uuid:page_id>/versions/": "GET*",
            "pages/<uuid:page_id>/versions/<uuid:pk>/": "GET*",
        },
    ),
    (("docs",), PZ, {"docs/": "GET*", "docs/<uuid:page_id>/sharing/": "GET PUT"}),
    # Requests
    (
        ("requests",),
        PZ,
        {
            "requests/": "POST",
            "requests/<str:ref>/": "GET PATCH",
            "requests/<str:ref>/ask-to-delete/": "POST",
            "requests/<uuid:request_id>/activity/": "GET",
            "requests/<uuid:request_id>/ask-again/": "POST",
            "requests/<uuid:request_id>/assign/": "POST",
            "requests/<uuid:request_id>/cancel/": "POST",
            "requests/<uuid:request_id>/comments/": "GET POST",
            "requests/<uuid:request_id>/comments/<uuid:comment_id>/": "PATCH DELETE",
            "requests/<uuid:request_id>/confirm/": "POST",
            "requests/<uuid:request_id>/deletion/": "POST DELETE",
            "requests/<uuid:request_id>/give-to-team/": "POST",
            "requests/<uuid:request_id>/join/": "POST",
            "requests/<uuid:request_id>/leave/": "POST",
            "requests/<uuid:request_id>/mentions/": "GET",
            "requests/<uuid:request_id>/priority/": "POST",
            "requests/<uuid:request_id>/rating/": "POST",
            "requests/<uuid:request_id>/release/": "POST",
            "requests/<uuid:request_id>/reopen/": "POST",
            "requests/<uuid:request_id>/resolve/": "POST",
            "requests/<uuid:request_id>/resubmit/": "POST",
            "requests/<uuid:request_id>/share/": "POST",
            "requests/<uuid:request_id>/status/": "POST",
            "requests/<uuid:request_id>/submit/": "POST",
            "requests/<uuid:request_id>/take/": "POST",
            "requests/<uuid:request_id>/unshare/": "POST",
            "me/requests/": "GET",
            "me/to-resolve/": "GET",
            "portal/departments/": "GET",
            "portal/types/": "GET",
            "portal/types/<uuid:type_id>/": "GET",
            "departments/<uuid:department_id>/requests/": "GET",
            "departments/<uuid:department_id>/request-types/": "GET POST",
            "departments/<uuid:department_id>/request-statuses/": "GET PUT",
            "departments/<uuid:department_id>/working-days/": "GET PUT",
            "departments/<uuid:department_id>/purge/": "GET POST DELETE",
            "departments/<uuid:department_id>/purge/agree/": "POST",
            "request-types/<uuid:type_id>/": "GET PATCH DELETE",
            "request-types/<uuid:type_id>/copy/": "POST",
            "request-types/<uuid:type_id>/publish/": "POST",
            "request-types/<uuid:type_id>/retire/": "POST",
        },
    ),
    # A task links what both areas hold.
    (
        ("requests", "work"),
        PZ,
        {
            "requests/<uuid:request_id>/link-task/": "POST",
            "requests/<uuid:request_id>/unlink-task/": "POST",
            "items/<uuid:issue_id>/requests/": "GET",
        },
    ),
    (
        ("requests", "files"),
        PZ,
        {
            "requests/<uuid:request_id>/files/": "POST",
            "requests/<uuid:request_id>/files/<uuid:file_id>/": "GET POST DELETE",
        },
    ),
    # Approvals
    (("approvals",), PZ, {"me/approvals/": "GET", "approvals/<uuid:assignment_id>/decide/": "POST"}),
    (("approvals", "requests"), PZ, {"me/requests-overview/": "GET"}),
    (
        ("approvals", "automations"),
        PZ,
        {"automation/approvals/": "GET", "automation/approvals/<uuid:approval_id>/": "GET POST"},
    ),
    # Forms
    (
        ("forms",),
        PZ,
        {
            "forms/": "GET POST",
            "forms/examples/": "GET",
            "forms/<uuid:form_id>/": "GET PATCH DELETE",
            "forms/<uuid:form_id>/answers/": "GET DELETE",
            "forms/<uuid:form_id>/answers/<uuid:answer_id>/": "GET DELETE",
            "forms/<uuid:form_id>/answers/export/": "POST?",
            "forms/<uuid:form_id>/copy/": "POST",
            "forms/<uuid:form_id>/count/": "GET",
            "forms/<uuid:form_id>/invite/": "POST",
            "forms/<uuid:form_id>/publish/": "POST",
            "forms/<uuid:form_id>/remind/": "POST",
            "forms/<uuid:form_id>/summary/": "GET",
        },
    ),
    (
        ("forms", "files"),
        PZ,
        {
            "forms/<uuid:form_id>/files/<uuid:file_id>/": "GET",
            "forms/<uuid:form_id>/pictures/": "POST",
            "forms/<uuid:form_id>/pictures/<uuid:picture_id>/": "GET",
            "forms/import/": "POST",
            "forms/import/look/": "POST?",
        },
    ),
    # Dashboards. What a card may show follows from the areas once more, see `ins.cards`.
    (
        ("dashboards",),
        PZ,
        {
            "dashboards/": "GET POST",
            "dashboards/preview/": "POST?",
            "dashboards/<uuid:dashboard_id>/": "GET PATCH DELETE",
            "dashboards/<uuid:dashboard_id>/copy/": "POST",
            "dashboards/<uuid:dashboard_id>/pdf/": "GET",
            "dashboards/<uuid:dashboard_id>/pin/": "PUT DELETE",
            "dashboards/<uuid:dashboard_id>/cards/": "POST",
            "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/": "PATCH DELETE",
            "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data/": "POST?",
            "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data.csv": "GET",
            "dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/items/": "POST?",
        },
    ),
    # Time and workload
    (
        ("time",),
        PZ,
        {
            "items/<uuid:issue_id>/time/": "GET* POST*",
            "items/<uuid:issue_id>/time/timer/": "POST",
            "time/entries/<uuid:entry_id>/": "PATCH DELETE",
            "time/timer/": "GET",
            "time/timer/pause/": "POST",
            "time/timer/resume/": "POST",
            "time/timer/stop/": "POST",
            "time/week/": "GET",
            "projects/<uuid:project_id>/time/lock/": "GET* PUT",
            "projects/<uuid:project_id>/budget/": "GET PUT",
            "projects/<uuid:project_id>/budget/expenses/": "POST",
            "projects/<uuid:project_id>/budget/expenses/<uuid:expense_id>/": "PUT",
            "projects/<uuid:project_id>/budget/rates/": "POST",
            "projects/<uuid:project_id>/budget/rates/<uuid:rate_id>/": "PUT",
            "departments/<uuid:department_id>/rate/": "GET PUT",
        },
    ),
    (
        ("time", "work"),
        PZ,
        {
            "workload/": "GET",
            "workload/items/<uuid:issue_id>/": "PUT",
            "workload/people/<uuid:user_id>/": "GET",
            "workload/places/": "GET",
            "workload/without-dates/": "GET",
            "workload/without-estimate/": "GET",
        },
    ),
    # Meetings
    (
        ("meetings",),
        PZ,
        {
            "meetings/<uuid:meeting_id>/notes/": "GET PUT",
            "meetings/calendar/": "GET POST",
            "meetings/calendar/<uuid:meeting_id>/": "PUT DELETE",
            "meetings/calendly/read-now/": "POST",
            "meetings/ended/": "GET",
            "meetings/ended/<uuid:issue_id>/": "POST",
            "meetings/meta/": "GET",
            "meetings/people/": "GET",
            "meetings/read/": "POST?",
            "meetings/shares/<uuid:viewer_id>/": "PUT DELETE",
        },
    ),
    (
        ("meetings", "work"),
        PZ,
        {
            "items/<uuid:issue_id>/meeting/": "PUT",
            "items/<uuid:issue_id>/meeting/notes/": "GET",
            "meetings/<uuid:meeting_id>/notes/actions/<uuid:action_id>/task/": "POST",
        },
    ),
    (("meetings", "requests", "work"), PZ, {"meetings/assigned/": "GET"}),
    (
        ("meetings", "organization"),
        PZ,
        {
            "settings/meetings/": "GET",
            "settings/meetings/calendly/event-types/": "GET",
            "settings/meetings/calendly/links/": "PUT",
            "settings/meetings/calendly/read-now/": "POST",
        },
    ),
    # Templates, repeating work and imports, which all make work
    (
        ("templates",),
        PZ,
        {
            "templates/": "GET POST",
            "templates/orphans/": "GET",
            "templates/rules/check/": "POST?",
            "templates/<uuid:template_id>/": "GET PATCH DELETE",
            "templates/<uuid:template_id>/duplicate/": "POST",
            "templates/<uuid:template_id>/hidden/": "PUT",
            "templates/<uuid:template_id>/owner/": "PUT",
            "templates/<uuid:template_id>/publish/": "POST",
            "templates/<uuid:template_id>/sharing/": "PUT",
            "templates/<uuid:template_id>/versions/": "GET",
            "templates/<uuid:template_id>/versions/<int:version>/restore/": "POST",
        },
    ),
    (
        ("templates", "work"),
        PZ,
        {
            "templates/from/": "POST",
            "templates/<uuid:template_id>/preview/": "POST?",
            "templates/<uuid:template_id>/runs/": "POST",
            "template-runs/": "GET",
            "template-runs/<uuid:run_id>/": "GET",
            "template-runs/<uuid:run_id>/retry/": "POST",
            "template-runs/<uuid:run_id>/undo/": "POST",
            "template-schedules/": "GET POST",
            "template-schedules/preview/": "POST?",
            "template-schedules/<uuid:schedule_id>/": "GET PATCH DELETE",
            "template-schedules/<uuid:schedule_id>/run-now/": "POST",
            "made-from/read/": "POST?",
            "projects/<uuid:project_id>/imports/": "GET POST",
            "projects/<uuid:project_id>/imports/<uuid:import_id>/": "GET",
            "projects/<uuid:project_id>/imports/<uuid:import_id>/problems/": "GET",
            "projects/<uuid:project_id>/imports/<uuid:import_id>/review/": "POST",
            "projects/<uuid:project_id>/imports/<uuid:import_id>/start/": "POST",
            "projects/<uuid:project_id>/imports/<uuid:import_id>/undo/": "POST",
        },
    ),
    # Automations. They go on without the token and with all rights of its person, so whoever sets one up needs the
    # areas of everything that a step can do.
    (
        ("automations",),
        PZ,
        {
            "automation/examples/": "GET",
            "automation/rules/": "GET",
            "automation/flows/<uuid:flow_id>/": "GET",
            "automation/flows/<uuid:flow_id>/versions/": "GET",
        },
    ),
    (
        # What set it off stands in the run: a work item, a request or the answers to a form. What one can choose for a
        # step names the statuses, request types and forms.
        ("automations", "work", "requests", "forms"),
        PZ,
        {
            "automation/catalogue/": "GET",
            "automation/options/": "GET",
            "automation/flows/<uuid:flow_id>/examples/": "GET",
            "automation/flows/<uuid:flow_id>/runs/": "GET",
            "automation/rules/<uuid:rule_id>/runs/": "GET",
            "automation/runs/<uuid:run_id>/": "GET",
        },
    ),
    (
        ("automations", "work", "requests", "approvals", "docs", "forms", "people"),
        PZ,
        {
            "automation/rules/": "POST",
            "automation/rules/<uuid:rule_id>/": "PATCH DELETE",
            "automation/flows/": "POST",
            "automation/flows/<uuid:flow_id>/": "PATCH DELETE",
            "automation/flows/<uuid:flow_id>/publish/": "POST",
            "automation/flows/<uuid:flow_id>/run/": "POST",
            "automation/flows/<uuid:flow_id>/state/": "POST",
            "automation/flows/<uuid:flow_id>/test/": "POST",
            "automation/flows/<uuid:flow_id>/versions/<int:number>/restore/": "POST",
            "automation/runs/<uuid:run_id>/again/": "POST",
            "automation/runs/<uuid:run_id>/cancel/": "POST",
        },
    ),
    # Clients and the reports for them
    (
        ("clients",),
        PZ,
        {
            "clients/": "GET POST",
            "clients/choices/": "GET",
            "clients/<uuid:client_id>/": "GET PATCH DELETE",
            "clients/<uuid:client_id>/archive/": "POST",
            "clients/<uuid:client_id>/restore/": "POST",
            "projects/<uuid:project_id>/clients/": "GET PUT",
        },
    ),
    (("clients", "files"), PZ, {"clients/<uuid:client_id>/logo/": "GET PUT DELETE"}),
    (
        ("clients", "work", "time"),
        PZ,
        {
            "projects/<uuid:project_id>/reports/": "GET POST",
            "projects/<uuid:project_id>/reports/preview/": "POST?",
            "projects/<uuid:project_id>/reports/widgets/": "GET",
            "reports/<uuid:report_id>/": "GET DELETE",
            "reports/<uuid:report_id>/again/": "POST",
            "reports/<uuid:report_id>/file/": "GET",
        },
    ),
    # People, departments and teams
    (
        ("people",),
        W,
        {
            "members/": "GET",
            "invitations/": "GET",
            "invitations/<uuid:pk>/": "DELETE",
        },
    ),
    (("people",), "api/users/me/", {"workspaces/<str:slug>/project-roles/": "GET"}),
    (
        ("people",),
        PZ,
        {
            "people/<uuid:user_id>/": "GET",
            "people/<uuid:user_id>/deactivate/": "POST",
            "people/<uuid:user_id>/hours/": "GET PUT",
            "people/<uuid:user_id>/leave/": "GET PUT DELETE",
            "people/away/": "GET",
            "departments/": "GET POST",
            "departments/<uuid:department_id>/": "GET PATCH",
            "departments/<uuid:department_id>/members/": "GET",
            "teams/": "GET POST",
            "teams/joinable/": "GET",
            "teams/<uuid:team_id>/": "GET PATCH DELETE",
            "teams/<uuid:team_id>/members/": "GET",
            "teams/<uuid:team_id>/join-requests/": "GET POST",
            "teams/<uuid:team_id>/join-requests/<uuid:join_id>/decline/": "POST",
            "me/teams/": "GET",
            "me/join-requests/": "GET",
            "me/leave/": "GET PUT DELETE",
            "audience-options/": "GET",
        },
    ),
    # Roles, and whatever gives people one. That goes on without the token, so nothing but this area does it. A token
    # never changes what its own account may do, see `access.reach`.
    (
        ("access",),
        PZ,
        {
            "roles/": "GET POST",
            "roles/<uuid:role_id>/": "PATCH",
            "grants/": "GET POST",
            "grants/<uuid:grant_id>/": "PATCH DELETE",
            "access/explain/": "GET",
            "places/": "GET",
        },
    ),
    (("access",), P, {"members/": "POST", "members/<uuid:pk>/": "PATCH DELETE"}),
    # Whoever comes into a team or a department gets the roles it has, and whoever comes back has all from before.
    (
        ("access", "people"),
        PZ,
        {
            "people/<uuid:user_id>/": "PATCH",
            "people/<uuid:user_id>/reactivate/": "POST",
            "departments/<uuid:department_id>/members/": "POST DELETE",
            "teams/<uuid:team_id>/members/": "POST PATCH DELETE",
            "teams/<uuid:team_id>/join-requests/<uuid:join_id>/approve/": "POST",
        },
    ),
    (("access", "people"), W, {"members/<uuid:pk>/": "PATCH"}),
    # What moves in the tree is open to other people afterwards.
    (("access", "work"), PZ, {"places/": "PUT", "places/preview/": "GET"}),
    # The usage of a team names whatever is shared with it.
    (
        ("people", "work", "docs", "requests", "forms", "dashboards", "templates"),
        PZ,
        {"teams/<uuid:team_id>/usage/": "GET"},
    ),
    # A department's page has its projects, its pinned docs and what one may ask it for.
    (
        ("people", "docs", "requests"),
        PZ,
        {"departments/<uuid:department_id>/home/": "GET PUT"},
    ),
    # What only the person has
    (
        ("personal",),
        PZ,
        {
            "me/personal-tasks/": "GET POST",
            "me/personal-tasks/<uuid:task_id>/": "PATCH DELETE",
            "me/notification-preferences/": "GET PUT",
        },
    ),
    # It becomes a work item.
    (("personal", "work"), PZ, {"me/personal-tasks/<uuid:task_id>/move/": "POST"}),
    (
        ("personal",),
        W,
        {
            "stickies/": "GET POST",
            "stickies/<uuid:pk>/": "PATCH DELETE",
            "quick-links/": "GET POST",
            "quick-links/<uuid:pk>/": "PATCH DELETE",
        },
    ),
    # A notice says what happened to a work item or a request, with its title and often a comment.
    (
        ("personal", "work", "requests"),
        W,
        {
            "users/notifications/": "GET",
            "users/notifications/unread/": "GET",
            "users/notifications/mark-all-read/": "POST",
            "users/notifications/<uuid:pk>/": "PATCH",
            "users/notifications/<uuid:pk>/read/": "POST DELETE",
            "users/notifications/<uuid:pk>/archive/": "POST DELETE",
        },
    ),
    (
        ("personal", "work", "docs"),
        W,
        {
            "recent-visits/": "GET",
            "user-favorites/": "GET POST",
            "user-favorites/<uuid:favorite_id>/": "PATCH DELETE",
            "user-favorites/<uuid:favorite_id>/group/": "GET",
        },
    ),
    (("personal",), "api/users/me/", {"": "GET PATCH", "profile/": "GET PATCH"}),
    # Files, together with the area of what they are attached to
    (
        ("files", "work"),
        FILES,
        {
            "projects/<uuid:project_id>/issues/<uuid:issue_id>/attachments/": "GET* POST*",
            "projects/<uuid:project_id>/issues/<uuid:issue_id>/attachments/<uuid:pk>/": "GET* PATCH* DELETE*",
        },
    ),
    # Those of descriptions, comments, drafts and docs. Which of them it is, only the file itself knows.
    (
        ("files", "work", "docs"),
        FILES,
        {
            "projects/<uuid:project_id>/": "POST",
            "projects/<uuid:project_id>/<uuid:pk>/": "GET* PATCH DELETE",
            "projects/<uuid:project_id>/download/<uuid:asset_id>/": "GET*",
            "": "POST",
            "<uuid:asset_id>/": "GET PATCH DELETE",
            "check/<uuid:asset_id>/": "GET",
            "download/<uuid:asset_id>/": "GET",
        },
    ),
    (("files", "personal"), "api/assets/v2/", {"user-assets/": "POST", "user-assets/<uuid:asset_id>/": "PATCH DELETE"}),
    # The whole organization
    (("organization",), "api/", {"workspaces/<str:slug>/": "GET PATCH"}),
    (
        ("organization",),
        PZ,
        {
            "settings/organization/": "GET PUT",
            "settings/working-days/": "GET PUT",
            "settings/forms/": "GET PUT",
            "settings/branding/": "GET",
            "settings/email/failures/": "GET",
            "settings/email/failures/retry-all/": "POST",
            "settings/email/failures/<uuid:email_id>/retry/": "POST",
            "settings/email/kinds/": "GET PUT",
            "fields/": "POST",
            "fields/<uuid:field_id>/": "PATCH DELETE",
            "fields/<uuid:field_id>/restore/": "POST",
            "labels/": "POST",
            "labels/<uuid:label_id>/": "PATCH DELETE",
            "status-sets/": "POST",
            "status-sets/<uuid:set_id>/": "PATCH DELETE",
            "status-sets/<uuid:set_id>/order/": "PUT",
            "status-sets/<uuid:set_id>/statuses/": "POST",
            "status-sets/<uuid:set_id>/statuses/<uuid:status_id>/": "PATCH DELETE",
            "jobs/failed/": "GET",
            "jobs/failed/<uuid:job_id>/retry/": "POST",
            "jobs/summary/": "GET",
            "backups/": "GET",
        },
    ),
    (("organization", "requests", "work"), PZ, {"overview/": "GET"}),
    (("audit",), PZ, {"audit/": "GET", "audit/actions/": "GET"}),
]

# {why a program does not find it: [(what the patterns begin with, {the rest: methods})]}
LEFT_OUT = {
    "Signing in, passwords, and what opens an account": [
        (
            "",
            {
                "auth/change-password/": "POST",
                "auth/email-check/": "POST",
                "auth/forgot-password/": "POST",
                "auth/get-csrf-token/": "GET",
                "auth/google/": "GET",
                "auth/google/callback/": "GET",
                "auth/reset-password/<uidb64>/<token>/": "POST",
                "auth/set-password/": "POST",
                "auth/sign-in/": "POST",
                "auth/sign-out/": "POST",
                "auth/sign-up/": "POST",
                "api/users/me/accounts/": "GET",
            },
        ),
        # The answer has the link that opens the new account.
        (W, {"invitations/": "POST"}),
        (
            PZ,
            {
                "settings/sign-in/": "GET",
                "settings/sign-in/<str:provider>/": "GET PUT",
                "settings/sign-in/<str:provider>/test/": "POST",
                "join/": "POST",
                "join/start/": "GET POST",
                "teams/<uuid:team_id>/link/": "GET POST DELETE",
            },
        ),
        # A program gets its access here, so it has none yet.
        (
            ".well-known/",
            {
                "oauth-protected-resource": "GET",
                "oauth-protected-resource/api/mcp": "GET",
                "oauth-protected-resource/api/mcp/": "GET",
                "oauth-authorization-server": "GET",
            },
        ),
        (
            PZ + "connect/",
            {"": "GET POST", "token/": "POST", "register/": "POST", "revoke/": "POST"},
        ),
    ],
    "A token never says anything about tokens": [
        (
            PZ,
            {
                "me/tokens/": "GET POST",
                "me/tokens/areas/": "GET",
                "me/tokens/<uuid:token_id>/": "PATCH DELETE",
                "me/tokens/<uuid:token_id>/rotate/": "POST",
                "tokens/": "GET",
                "tokens/<uuid:token_id>/": "DELETE",
                "settings/tokens/": "GET PUT",
                "service-accounts/": "GET POST",
                "service-accounts/<uuid:account_id>/": "GET PATCH DELETE",
                "service-accounts/<uuid:account_id>/pause/": "POST",
                "service-accounts/<uuid:account_id>/resume/": "POST",
                "service-accounts/<uuid:account_id>/picture/": "PUT DELETE",
                "service-accounts/<uuid:account_id>/tokens/": "GET POST",
                "service-accounts/<uuid:account_id>/tokens/<uuid:token_id>/": "PATCH DELETE",
                "service-accounts/<uuid:account_id>/tokens/<uuid:token_id>/rotate/": "POST",
            },
        ),
    ],
    "The owner, emergency access, the first setup and the console": [
        (
            PZ,
            {
                "org/owner/transfer/": "POST",
                # The page of one item for whoever opened it that way.
                "items/<str:number>/": "GET",
                "items/<str:number>/emergency-access/": "POST DELETE",
                "setup/": "GET POST",
                "setup/code/": "POST",
                "setup/departments/": "GET POST",
                "setup/example/": "GET POST DELETE",
                "setup/guide/": "GET PATCH",
                "setup/way-back/": "GET POST",
            },
        ),
        (
            "api/",
            {
                "instances/": "GET PATCH",
                "instances/admins/": "GET",
                "instances/admins/me/": "GET",
                "instances/admins/sign-in/": "POST",
                "instances/admins/sign-out/": "POST",
                "instances/configurations/": "GET PATCH",
                "instances/configurations/disable-email-feature/": "DELETE",
                "instances/email-credentials-check/": "POST",
                "users/me/instance-admin/": "GET",
            },
        ),
    ],
    "The server itself, which a program neither looks after nor changes": [
        (
            PZ + "settings/server/",
            {"": "GET", "releases/": "GET PUT POST", "update/": "GET POST"},
        ),
    ],
    "Secrets of connections to other services": [
        (
            PZ,
            {
                "automation/connections/": "GET POST",
                "automation/connections/<uuid:connection_id>/": "PATCH DELETE",
                "automation/connections/<uuid:connection_id>/check/": "POST",
                "automation/connections/<uuid:connection_id>/sign-in/": "POST",
                "automation/connections/callback/<str:kind>/": "GET",
                "settings/automation/apps/": "GET PUT",
                "settings/email/": "GET PUT",
                "settings/email/test/": "POST",
                "settings/meetings/calendly/": "PUT DELETE",
                "settings/meetings/calendly/test/": "POST",
                "meetings/calendly/": "GET PUT DELETE",
                "forms/google/": "GET POST DELETE",
                "forms/google/import/": "POST",
                "forms/google/look/": "POST",
                "forms/<uuid:form_id>/google/": "POST DELETE",
            },
        ),
    ],
    "The assistant and what a model writes": [
        (
            PZ,
            {
                "ai/assistant/ask": "POST",
                "ai/connections/": "GET POST",
                "ai/connections/<uuid:connection_id>/": "GET PATCH DELETE",
                "ai/connections/<uuid:connection_id>/models/": "POST",
                "ai/connections/<uuid:connection_id>/test/": "POST",
                "ai/connections/<uuid:connection_id>/usage/": "GET",
                "ai/connections/models/": "POST",
                "ai/connections/test/": "POST",
                "ai/fill": "POST",
                "ai/speech/": "POST",
                "ai/test": "POST",
                "ai/types/": "GET",
                "ai/types/<str:capability>/": "PATCH",
                "ai/types/assign-all/": "POST",
                "ai/write": "POST",
                "assistant/meta/": "GET",
                "assistant/run/": "POST",
                "assistant/runs/latest/": "GET",
                "dashboards/ai-draft/": "GET POST",
                "settings/ai/": "GET PUT",
                "settings/ai/models/": "POST",
                "settings/ai/speech/": "GET PUT",
            },
        ),
    ],
    "Sent in pieces, after the check of the token is over": [
        (PZ, {"audit/export/": "GET"}),
        (P, {"pages/<uuid:page_id>/description/": "GET"}),
        (W, {"pages/<uuid:page_id>/live-access/": "GET"}),
    ],
    "A file that is made later and kept where every browser of the person finds it": [
        (PZ, {"exports/work-items/": "POST"}),
        (W, {"export-issues/": "GET POST", "user-activity/<uuid:user_id>/export/": "POST"}),
    ],
    "Open to people without an account": [
        (
            PZ,
            {
                "automation/hooks/<str:key>/": "POST",
                "f/<str:form_key>/": "GET",
                "f/<str:form_key>/answers/": "POST PUT",
                "f/<str:form_key>/challenge/": "GET",
                "f/<str:form_key>/files/": "POST",
                "f/<str:form_key>/pictures/<uuid:picture_id>/": "GET",
                "branding/": "GET",
                "branding/files/favicon": "GET",
                "branding/files/logo_dark": "GET",
                "branding/files/logo_light": "GET",
                "health/live": "GET",
                "health/ready": "GET",
            },
        ),
        ("", {"": "GET", "robots.txt": "GET", "api/assets/v2/static/<uuid:asset_id>/": "GET"}),
    ],
    "Only for the pages of the app: what they show, how, and their help": [
        (
            PZ,
            {
                "help/": "GET",
                "help/<slug:key>/": "GET",
                "home/shortcuts/": "GET",
                "me/work-tabs/": "GET",
                "settings/branding/": "PUT",
                "settings/branding/preview/": "POST",
                "support/": "POST",
            },
        ),
        (
            "api/users/",
            {
                "last-visited-workspace/": "GET",
                "me/onboard/": "PATCH",
                "me/tour-completed/": "PATCH",
                "me/settings/": "GET",
            },
        ),
        (
            W,
            {
                "home-preferences/": "GET",
                "home-preferences/<str:key>/": "PATCH",
                "sidebar-preferences/": "GET PATCH",
                "user-properties/": "GET PATCH",
                "workspace-views/": "POST",
            },
        ),
        (
            P,
            {
                "preferences/member/<uuid:member_id>/": "GET PATCH",
                "user-properties/": "GET PATCH",
                "cycles/<uuid:cycle_id>/user-properties/": "GET PATCH",
                "modules/<uuid:module_id>/user-properties/": "GET PATCH",
            },
        ),
        (
            FILES,
            {
                "duplicate-assets/<uuid:asset_id>/": "POST",
                "restore/<uuid:asset_id>/": "POST",
                "projects/<uuid:project_id>/<uuid:entity_id>/bulk/": "POST",
            },
        ),
    ],
    "It has no areas of its own, because its tools call the rows above": [("", {MCP: "POST"})],
    "Another address does the same": [
        # `organization` and `me`
        ("api/users/me/", {"workspaces/": "GET", "notification-preferences/": "GET PATCH"}),
        (W, {"workspace-members/me/": "GET"}),
        # `people/…/deactivate`: this one only says so.
        (W, {"members/<uuid:pk>/": "DELETE"}),
        # `me/favorites`
        (W, {"user-favorite-projects/": "GET POST", "user-favorite-projects/<uuid:project_id>/": "DELETE"}),
        (
            P,
            {
                "favorite-pages/<uuid:page_id>/": "POST DELETE",
                "user-favorite-cycles/": "POST",
                "user-favorite-cycles/<uuid:cycle_id>/": "DELETE",
                "user-favorite-modules/": "POST",
                "user-favorite-modules/<uuid:module_id>/": "DELETE",
                "user-favorite-views/": "POST",
                "user-favorite-views/<uuid:view_id>/": "DELETE",
                # The list of work items
                "v2/issues/": "GET",
            },
        ),
        (PZ, {"dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data.csv/": "GET"}),
    ],
}

# Public names by rule: ours as they are, Plane's below the one organization, and these words for theirs.
_BEGINNINGS = (
    (PZ, ""),
    ("api/assets/v2/user-assets/", "me/files/"),
    (
        FILES + "projects/<uuid:project_id>/issues/<uuid:issue_id>/",
        "projects/<uuid:project_id>/issues/<uuid:issue_id>/",
    ),
    (FILES + "projects/<uuid:project_id>/", "projects/<uuid:project_id>/files/"),
    (FILES, "files/"),
    (W + "users/notifications/", "me/notifications/"),
    (W, ""),
    ("api/users/me/", "me/"),
    ("api/", ""),
)
_WORDS = {
    "issues": "work-items",
    "items": "work-items",
    "pages": "docs",
    "inbox-issues": "intake",
    "archived-issues": "archived-work-items",
    "deleted-issues": "deleted-work-items",
    "cycle-issues": "work-items",
    "transfer-issues": "transfer",
    "issue-links": "links",
    "module-links": "links",
    "issue-labels": "labels",
    "issue-relation": "relations",
    "sub-issues": "sub-items",
    "estimate-points": "points",
    "advance-analytics": "analytics",
    "stickies": "me/stickies",
    "quick-links": "me/quick-links",
    "recent-visits": "me/recent",
    "user-favorites": "me/favorites",
    "draft-issues": "me/drafts",
}
# Where the rule gives a bad name, or one that another address has.
_NAMES = {
    "api/users/me/": "me/account",
    "api/users/me/workspaces/<str:slug>/project-roles/": "me/project-roles",
    "api/workspaces/<str:slug>/": "organization",
    W + "views/": "organization-views",
    W + "views/<uuid:pk>/": "organization-views/<uuid:pk>",
    W + "labels/": "project-labels",
    W + "entity-search/": "search/suggestions",
    W + "draft-to-issue/<uuid:draft_id>/": "me/drafts/<uuid:draft_id>/publish",
    W + "advance-analytics-stats/": "analytics/stats",
    W + "advance-analytics-charts/": "analytics/charts",
    W + "user-activity/<uuid:user_id>/": "people/<uuid:user_id>/activity",
    W + "user-issues/<uuid:user_id>/": "people/<uuid:user_id>/work-items",
    W + "user-profile/<uuid:user_id>/": "people/<uuid:user_id>/profile",
    W + "user-stats/<uuid:user_id>/": "people/<uuid:user_id>/stats",
    P + "advance-analytics-stats/": "projects/<uuid:project_id>/analytics/stats",
    P + "advance-analytics-charts/": "projects/<uuid:project_id>/analytics/charts",
    P + "project-members/me/": "projects/<uuid:project_id>/members/me",
    P + "issues/list/": "projects/<uuid:project_id>/work-items/several",
    P + "issues-detail/": "projects/<uuid:project_id>/work-items/detailed",
    P + "search-issues/": "projects/<uuid:project_id>/work-items/search",
    P + "issue-dates/": "projects/<uuid:project_id>/work-items/dates",
    P + "bulk-archive-issues/": "projects/<uuid:project_id>/work-items/archive-several",
    P + "bulk-delete-issues/": "projects/<uuid:project_id>/work-items/delete-several",
    P + "intake-state/": "projects/<uuid:project_id>/intake/state",
    P + "intake-work-items/<uuid:work_item_id>/description-versions/": (
        "projects/<uuid:project_id>/intake/<uuid:work_item_id>/description-versions"
    ),
    P + "intake-work-items/<uuid:work_item_id>/description-versions/<uuid:pk>/": (
        "projects/<uuid:project_id>/intake/<uuid:work_item_id>/description-versions/<uuid:pk>"
    ),
    P + "pages/<uuid:page_id>/description/": "projects/<uuid:project_id>/docs/<uuid:page_id>/content",
    ITEM + "remove-relation/": "projects/<uuid:project_id>/work-items/<uuid:issue_id>/relations/remove",
}


def _public(route):
    if route in _NAMES:
        return _NAMES[route]
    for beginning, name in _BEGINNINGS:
        if route.startswith(beginning):
            route = name + route[len(beginning) :]
            break
    return "/".join(_WORDS.get(word, word) for word in route.strip("/").split("/"))


_METHOD = re.compile(r"([A-Z]+)(\*?)(\??)")


def _rows():
    for areas, beginning, routes in _TABLE:
        for rest, methods in routes.items():
            for text in methods.split():
                method, limited, reads = _METHOD.fullmatch(text).groups()
                level = READ if method == "GET" or reads else WRITE
                yield Row(beginning + rest, method, _public(beginning + rest), areas, level, bool(limited))


# {(pattern, method): Row}
ROWS = {}
for _row in _rows():
    if (_row.route, _row.method) in ROWS:
        raise ValueError(f"Two rows for {_row.method} {_row.route}")
    ROWS[_row.route, _row.method] = _row


def row_of(route, method):
    """The row of an address that Django has found, or None. A `HEAD` is a `GET` without the body."""
    return ROWS.get((route, "GET" if method == "HEAD" else method))
