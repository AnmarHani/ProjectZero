# SPDX-License-Identifier: AGPL-3.0-only

"""Every address of the server is open to programs under a name and for some areas, or is left out for a reason."""

from collections import Counter

import pytest
from django.urls import resolve

from projectzero.auto import registry
from projectzero.auto.flow import steps
from projectzero.ins import sources
from projectzero.org.gate.decisions import decision_for
from projectzero.org.gate.patterns import all_patterns, methods_of
from projectzero.org.tokens import addresses, v1
from projectzero.org.tokens.areas import AREAS, READ_ONLY

pytestmark = [pytest.mark.unit, pytest.mark.feature("security")]

SAMPLE = {"uuid": "11111111-1111-4111-8111-111111111111", "int": "3"}
# Rows for limited tokens whose view checks the place by itself. A row of Plane has the gate, which does it for all.
READ_BY_HAND = {
    "api/timezones/",
    "api/pz/api-reference/",
    "api/pz/me/",
    "api/pz/tree/",
    "api/pz/docs/",
    "api/pz/service-accounts/names/",
    "api/pz/items/values/read/",
    "api/pz/items/<uuid:issue_id>/values/",
    "api/pz/items/effort/read/",
    "api/pz/items/<uuid:issue_id>/effort/",
    "api/pz/items/<uuid:issue_id>/team/",
    "api/pz/items/<uuid:issue_id>/time/",
    "api/pz/projects/<uuid:project_id>/task-types/",
    "api/pz/projects/<uuid:project_id>/items/<uuid:issue_id>/task-type/",
    "api/pz/projects/<uuid:project_id>/time/lock/",
    v1.FILES + "projects/<uuid:project_id>/issues/<uuid:issue_id>/attachments/",
    v1.P + "issues/<uuid:issue_id>/history/",
    v1.P + "issue-labels/",
    v1.P + "issue-labels/<uuid:pk>/",
    v1.P + "members/",
    v1.P + "states/",
    v1.P + "states/<uuid:pk>/",
    v1.P + "views/",
    v1.P + "views/<uuid:pk>/",
}
# What each trigger and step of an automation reads or changes, by area. What only starts one, decides inside it or
# sends something out through a connected app, AI or email has none: the text of the area "automations" tells of that.
STEPS = {
    "work": """
        task_created task_status_changed task_field_changed task_date task_commented
        task_assign task_followers task_status task_comment task_update task_create task_find
        created status_changed field_changed date_reached
        assign set_status set_field comment follow create_task
    """,
    "requests": """
        request_submitted request_approved request_rejected request_status_changed request_resolved request_reopened
        request_field_changed request_date
        request_assign request_status request_field request_note request_create
    """,
    "approvals": "ask_approval",
    "forms": "form_answered",
    "people": "notify",
    None: """
        manual schedule webhook if only_if switch for_each wait set_values stop script http send_email
        ai_write ai_extract ai_choose slack_message teams_message google_event outlook_event
        sheets_append sheets_update sheets_read excel_append excel_read
    """,
}


def left_out():
    return [
        (beginning + rest, method)
        for groups in v1.LEFT_OUT.values()
        for beginning, routes in groups
        for rest, methods in routes.items()
        for method in methods.split()
    ]


def test_every_address_is_for_programs_or_left_out_for_a_reason():
    there = {
        (route, method)
        for route, view in all_patterns().items()
        for method in methods_of(view)
        if (decision := decision_for(route, method)) and decision.kind != "disabled"
    }
    times = Counter([*v1.ROWS, *left_out()])
    assert sorted(there - times.keys()) == [], "Give these a row or a reason in projectzero/org/tokens/v1.py"
    assert sorted(times.keys() - there) == [], "Gone: remove these from projectzero/org/tokens/v1.py"
    assert [address for address, count in times.items() if count > 1] == [], "In both lists"


def test_every_public_name_leads_to_its_own_address():
    names = Counter((addresses._shape(row.public), row.method) for row in v1.ROWS.values())
    assert [name for name, count in names.items() if count > 1] == [], "Two addresses with one name"
    for row in v1.ROWS.values():
        public = addresses._PARAMETER.sub(lambda found: SAMPLE.get(found[1], "abc"), row.public)
        for end in ("", "/"):
            path = addresses.find(f"/api/v1/{public}{end}", "northwind").get(row.method)
            assert path and resolve(path).route == row.route, f"{row.method} {row.public}"


def test_names_are_words_that_a_developer_knows():
    for row in v1.ROWS.values():
        words = addresses._PARAMETER.sub("", row.public).split("/")
        assert not {"issues", "issue", "pages", "inbox", "pz", "workspaces"} & {
            part for word in words for part in word.split("-")
        }, row.public


def test_the_areas_of_the_table_exist():
    used = {area for row in v1.ROWS.values() for area in row.areas}
    assert used == set(AREAS)
    assert not [row for row in v1.ROWS.values() if row.level == "write" and READ_ONLY & set(row.areas)]
    assert set(sources.AREAS) == set(sources._sources)
    assert {area for areas in sources.AREAS.values() for area in areas} <= set(AREAS)


def test_the_rows_of_automations_name_the_area_of_every_step():
    """A new trigger or step needs a line above, and its area in the rows of `v1.py`."""
    there = {*steps.KINDS, *registry.TRIGGERS, *registry.ACTIONS}
    there |= {*registry._REQUEST_TRIGGERS, *registry._REQUEST_ACTIONS}
    named = Counter(kind for kinds in STEPS.values() for kind in kinds.split())
    assert sorted(there - named.keys()) == [], "Say in `STEPS` what these read or change"
    assert sorted(named.keys() - there) == [], "Gone: remove these from `STEPS`"
    assert set(named.values()) == {1}

    [writes] = {row.areas for row in v1.ROWS.values() if row.areas[:1] == ("automations",) and row.level == "write"}
    assert STEPS.keys() - {None} <= set(writes)
    triggers = {*registry.TRIGGERS, *registry._REQUEST_TRIGGERS}
    triggers |= {kind for kind, spec in steps.KINDS.items() if spec.group == "triggers"}
    start = {area for area, kinds in STEPS.items() if area and triggers & set(kinds.split())}
    runs = {row.areas for row in v1.ROWS.values() if row.level == "read" and "/runs/" in row.route}
    assert len(runs) == 1 and start <= set(*runs)


def test_a_limited_token_only_reaches_what_was_read_for_it():
    limited = [row for row in v1.ROWS.values() if row.limited]
    unchecked = {row.route for row in limited if decision_for(row.route, row.method).kind != "project"}
    assert unchecked == READ_BY_HAND


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/",
        "/api/v1//projects",
        "/api/v1/projects//",
        "/api/v1/projects/../me",
        "/api/v1/me/tokens",
        "/api/v1/nothing",
        "/api/v1/projects/1/work-items",
        "/api/v1/projects/11111111-1111-4111-8111-111111111111//work-items",
    ],
)
def test_other_paths_lead_nowhere(path):
    assert addresses.find(path, "northwind") == {}
