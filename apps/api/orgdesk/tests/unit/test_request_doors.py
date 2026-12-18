# SPDX-License-Identifier: AGPL-3.0-only

"""Nobody reaches a request around the rule: the ways to do it are closed or on a list here."""

import re
from pathlib import Path

import pytest

import orgdesk
from orgdesk.req.models import Assignment, Decision, Request, Step, UnscopedAccess

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-04.6")]

OURS = Path(orgdesk.__file__).parent

# File -> why it may read requests without asking who sees them.
UNSCOPED = {"req/jobs.py": "Closes a resolved request, and tells nobody what is in it"}

# File -> why it may read work items, comments or answers itself. Besides these, only what writes the content of a
# request and what decides about access.
READS_ITEMS = {
    "ai/assistant/sight.py": "For the assistant: items and their comments, only in projects read through a role",
    "ins/overview.py": "How many tasks each project has, only projects where roles are held, so never requests",
    "core/notify.py": "The project of an item, after `can_open`, and the items of a project whose notices are deleted",
    "items/item_values.py": "Items of projects the person may read, and the number of related ones they can open",
    "items/formulas.py": "Items of projects, never a queue, to store formula results; people read them through values",
    "items/exports.py": "Items of projects where the person is an active member, never a queue, for an export file",
    "items/load_seed.py": "Made-up items of the load test, only in its own projects, which are never a queue",
    "items/meetings.py": "One item of a project read through a role, never a request, to make it a meeting",
    "items/meeting_upkeep.py": "The two dates of items that have a meeting, by their IDs; it shows nothing",
    "items/calendly/reading.py": "The two dates of the Meetings it made from Calendly, by their IDs; it shows nothing",
    "org/gate/audit_actions.py": "The numbers of the items that Plane has deleted in a project of the caller",
    "org/emergency.py": "The item with a number, only in projects where roles are held, so never a request",
    "org/views/item_view.py": "The item that `org/emergency.py` found and what belongs to it, after `can_open`",
    "proj/tpl/runs.py": "What a template run made, by the IDs it wrote, and its top item in projects its creator reads",
    "proj/tpl/capture.py": "The work item or cycle saved as a template, with what below it the person may read",
    "proj/tpl/schedules.py": "Whether the top item that a schedule made is finished, by the ID it wrote; shows nothing",
    "proj/time_entries.py": "Items of projects read through a role, never a request, to log time and name them",
}
MAY_READ_ITEMS = ("items/values.py", "org/access/", "req/content/", "req/service/")


def files_with(pattern, folder=""):
    files = {str(path.relative_to(OURS)): path.read_text() for path in (OURS / folder).rglob("*.py")}
    return {name for name, text in files.items() if not name.startswith("tests/") and re.search(pattern, text)}


@pytest.mark.parametrize(
    "ask",
    [
        lambda requests: requests.all(),
        lambda requests: requests.filter(),
        lambda requests: requests.count(),
        lambda requests: requests.create(),
        lambda requests: requests.select_related(),
        lambda requests: requests.in_bulk(),
    ],
)
@pytest.mark.parametrize("model", [Request, Step, Assignment, Decision])
def test_requests_are_not_read_without_saying_who_asks(model, ask):
    with pytest.raises(UnscopedAccess):
        ask(model.objects)


def test_who_reads_all_of_them_is_on_the_list():
    assert files_with(r"\.system\(") == set(UNSCOPED)
    assert files_with(r"_(base|default)_manager", "req") == set()


def test_who_reads_items_is_on_the_list():
    found = files_with(r"\b(Issue|IssueComment|IssueActivity|Value)\.(_\w+_manager|\w*objects)\b")
    assert {name for name in found if not name.startswith(MAY_READ_ITEMS)} == set(READS_ITEMS)


def test_one_place_changes_the_status():
    """A draft begins with one. After that it is never only a column: Plane's state and the history go with it."""
    assert files_with(r"\.status(_id)?\s*=(?!=)|update\([^)]*\bstatus", "req") == {"req/service/base.py"}
