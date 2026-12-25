# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import ast

import pytest

from projectzero.core.permissions import CATALOGUE
from projectzero.core.routing import DECLARED, PZ_PREFIX
from projectzero.core.views import ACCESS_RULES, PzAPIView
from projectzero.org.gate.disabled import P, W
from projectzero.org.gate.patterns import all_patterns, class_of
from projectzero.tests.meta.declared import TESTS, declared_tests

pytestmark = [pytest.mark.unit, pytest.mark.feature("coverage")]

# Each route with a custom read or write rule names the contract tests that exercise it.
# The canary suite also covers data-returning methods of these routes.
PROJECT = "projects/<uuid:project_id>/"
TEAM = "teams/<uuid:team_id>/"
REQUEST = "requests/<uuid:request_id>/"
TYPE = "request-types/<uuid:type_id>/"
FLOW = "automation/flows/<uuid:flow_id>/"

CUSTOM_RULES = {
    PZ_PREFIX + route: f"contract/test_{suite}.py"
    for suite, routes in {
        "assistant_ask": ("ai/assistant/ask",),
        "assistant_meta": ("assistant/meta/",),
        "assistant_run": ("assistant/run/", "assistant/runs/latest/"),
        "approvals_api": ("me/approvals/", "approvals/<uuid:assignment_id>/decide/", REQUEST + "resubmit/"),
        "department_requests": ("departments/<uuid:department_id>/requests/",),
        "department_home": ("departments/<uuid:department_id>/home/",),
        "explain": ("access/explain/",),
        "fields_api": ("fields/", "fields/<uuid:field_id>/", "fields/<uuid:field_id>/restore/"),
        "move": ("places/preview/",),
        "timeline": ("timeline/",),
        "rules_api": (
            "automation/options/",
            "automation/rules/",
            "automation/rules/<uuid:rule_id>/",
            "automation/rules/<uuid:rule_id>/runs/",
        ),
        "flow_api": (
            "automation/catalogue/",
            "automation/examples/",
            "automation/flows/",
            FLOW,
            *(FLOW + end + "/" for end in ("publish", "state", "versions", "examples", "test", "run", "runs")),
            FLOW + "versions/<int:number>/restore/",
            *("automation/runs/<uuid:run_id>/" + end for end in ("", "cancel/", "again/")),
        ),
        "connections_api": (
            "automation/connections/",
            *("automation/connections/<uuid:connection_id>/" + end for end in ("", "check/", "sign-in/")),
        ),
        "flow_steps": ("automation/approvals/", "automation/approvals/<uuid:approval_id>/"),
        "folders": ("places/", "folders/", "departments/<uuid:department_id>/folders/", "folders/<uuid:folder_id>/"),
        "formula_check_api": ("formulas/check/",),
        "item_values": ("items/values/read/", "items/<uuid:issue_id>/values/"),
        "request_teams": tuple(REQUEST + command + "/" for command in ("give-to-team", "join", "leave")),
        "request_ratings": (REQUEST + "rating/",),
        "lifecycle_api": tuple(
            REQUEST + command + "/"
            for command in ("take", "release", "assign", "priority", "status", "resolve", "confirm", "reopen")
        ),
        "sharing": (REQUEST + "share/", REQUEST + "unshare/"),
        "request_tasks": (REQUEST + "link-task/", REQUEST + "unlink-task/", "items/<uuid:issue_id>/requests/"),
        "meeting_write": ("items/<uuid:issue_id>/meeting/",),
        "meetings_ended": ("meetings/ended/", "meetings/ended/<uuid:issue_id>/"),
        "meetings_read": ("meetings/meta/", "meetings/read/"),
        "emergency_access": ("items/<str:number>/",),
        "lists": (PROJECT + "kind/",),
        "request_activity": (REQUEST + "activity/", REQUEST + "mentions/"),
        "request_comments": (REQUEST + "comments/", REQUEST + "comments/<uuid:comment_id>/"),
        "request_files": (REQUEST + "files/", REQUEST + "files/<uuid:file_id>/"),
        "requests_write": ("requests/", "requests/<str:ref>/", REQUEST + "submit/", REQUEST + "cancel/"),
        "ask_again": (REQUEST + "ask-again/",),
        "request_types": ("departments/<uuid:department_id>/request-types/", TYPE, TYPE + "publish/", TYPE + "retire/"),
        "request_purge": (
            REQUEST + "deletion/",
            "departments/<uuid:department_id>/purge/",
            "departments/<uuid:department_id>/purge/agree/",
        ),
        "copy_type": (TYPE + "copy/",),
        "roles_grants": ("grants/", "grants/<uuid:grant_id>/"),
        "imports": tuple(
            PROJECT + "imports/" + end
            for end in ("", *(f"<uuid:import_id>/{part}" for part in ("", "review/", "start/", "undo/", "problems/")))
        ),
        "task_types": (
            PROJECT + "task-types/",
            PROJECT + "task-types/<uuid:task_type_id>/",
            PROJECT + "items/<uuid:issue_id>/task-type/",
        ),
        "shared_labels": ("labels/", "labels/<uuid:label_id>/"),
        "status_sets": (
            "status-sets/",
            "status-sets/<uuid:set_id>/",
            "status-sets/<uuid:set_id>/statuses/",
            "status-sets/<uuid:set_id>/statuses/<uuid:status_id>/",
            "status-sets/<uuid:set_id>/order/",
            PROJECT + "status-set/",
            PROJECT + "status-set/preview/",
        ),
        "team_work": (
            "items/team-options/",
            "items/<uuid:issue_id>/team/",
            *("items/<uuid:issue_id>/team/" + word + "/" for word in ("take", "join", "leave")),
        ),
        "team_joins": (
            TEAM + "link/",
            TEAM + "join-requests/",
            TEAM + "join-requests/<uuid:join_id>/approve/",
            TEAM + "join-requests/<uuid:join_id>/decline/",
        ),
        "teams": ("teams/", TEAM, TEAM + "members/", TEAM + "usage/"),
        "teams_departments": (
            "departments/<uuid:department_id>/",
            "departments/<uuid:department_id>/members/",
            "audience-options/",
        ),
        "budgets": (
            PROJECT + "budget/",
            PROJECT + "budget/expenses/",
            PROJECT + "budget/expenses/<uuid:expense_id>/",
            PROJECT + "budget/rates/",
            PROJECT + "budget/rates/<uuid:rate_id>/",
        ),
        "clients": (PROJECT + "clients/",),
        "client_reports": (
            *(PROJECT + end + "/" for end in ("reports", "reports/widgets", "reports/preview", "health")),
            *("reports/<uuid:report_id>/" + end for end in ("", "again/", "file/")),
        ),
        "effort": ("items/effort/read/", "items/<uuid:issue_id>/effort/"),
        "workload": (
            "people/<uuid:user_id>/hours/",
            "workload/",
            "workload/places/",
            "workload/people/<uuid:user_id>/",
            "workload/items/<uuid:issue_id>/",
            "workload/without-estimate/",
            "workload/without-dates/",
        ),
        "time_entries": (
            "items/<uuid:issue_id>/time/",
            "items/<uuid:issue_id>/time/timer/",
            "time/entries/<uuid:entry_id>/",
            PROJECT + "time/lock/",
        ),
    }.items()
    for route in routes
}
CUSTOM_RULES.update(
    {
        P + "issues/<uuid:issue_id>/history/": "contract/test_relations.py",
        P + "issue-labels/": "contract/test_shared_labels.py",
        P + "issue-labels/<uuid:pk>/": "contract/test_shared_labels.py",
        P + "states/": "contract/test_plane_states.py",
        P + "states/<uuid:pk>/": "contract/test_plane_states.py",
        P + "states/<uuid:pk>/mark-default/": "contract/test_plane_states.py",
        P + "members/": "contract/test_projects_members.py",
        P + "members/<uuid:pk>/": "contract/test_projects_members.py",
        W + "projects/": "contract/test_projects_members.py",
        P + "views/": "contract/test_view_sharing.py",
        P + "views/<uuid:pk>/": "contract/test_view_sharing.py",
        W + "views/": "contract/test_view_sharing.py",
        W + "views/<uuid:pk>/": "contract/test_view_sharing.py",
        "api/assets/v2/workspaces/<str:slug>/": "contract/test_without_workspace_admin.py",
        "api/assets/v2/workspaces/<str:slug>/<uuid:asset_id>/": "contract/test_without_workspace_admin.py",
        "api/assets/v2/workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/attachments/": (
            "contract/test_without_workspace_admin.py"
        ),
    }
)


def test_every_projectzero_route_has_valid_rules_and_custom_coverage():
    custom = set()
    for route, view in all_patterns().items():
        cls = class_of(view)
        if route not in DECLARED and (cls is None or not issubclass(cls, PzAPIView)):
            continue
        kwargs = getattr(view, "initkwargs", getattr(view, "view_initkwargs", {}))
        rule = kwargs.get("access_rule", getattr(cls, "access_rule", None))
        write_rule = kwargs.get("write_rule", getattr(cls, "write_rule", None)) or rule
        assert rule in ACCESS_RULES or rule in CATALOGUE, (route, rule)
        assert write_rule in ACCESS_RULES or write_rule in CATALOGUE, (route, write_rule)
        if "custom" in (rule, write_rule):
            custom.add(route)

    assert custom - CUSTOM_RULES.keys() == set(), "Add the covering tests for each new custom rule"
    assert CUSTOM_RULES.keys() - custom == set(), "Remove coverage entries for routes without a custom rule"


def test_custom_routes_reference_test_suites():
    for suite in set(CUSTOM_RULES.values()):
        path = TESTS / suite
        assert path.is_file(), suite
        assert list(declared_tests(ast.parse(path.read_text(encoding="utf-8")))), suite
