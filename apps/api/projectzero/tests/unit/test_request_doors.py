# SPDX-License-Identifier: AGPL-3.0-only

"""Nobody reaches a request around the rule: the ways to do it are closed or on a list here."""

import re
from pathlib import Path

import pytest

import projectzero
from projectzero.req.models import Assignment, Decision, Request, Step, Target, UnscopedAccess
from projectzero.req.rating_models import Rating

pytestmark = [pytest.mark.unit, pytest.mark.feature("access")]

OURS = Path(projectzero.__file__).parent

# File -> why it may read requests without asking who sees them.
UNSCOPED = {
    "req/flows.py": "The requester of the request that a run is about, for a step that names them by role",
    "req/jobs.py": "Closes resolved requests, checks steps and deletes unused files. Notices go only to readers",
    "req/service_accounts.py": "Whether an account that a person is responsible for has sent any. Only that is told",
    "req/standins.py": "Chooses who decides for an approver on leave. Only the one who is chosen is told",
    "req/overview.py": "Counts by request type, for the overview of the organization. No request leaves it",
    "req/visibility.py": "Finds a sent request by its number for emergency access, which records who asks and why",
    "req/service/purge.py": (
        "Locks a request that an org admin asks to delete by its number, without showing it, and counts and deletes "
        "the ended requests of a department for its managers and the org admins, without showing them"
    ),
    "req/statuses.py": "Gives the requests of a deleted status another one, and tells nothing of them",
    "req/service/lifecycle.py": "On access changes releases only requests whose current resolver lost the right",
}

# File -> why it may read work items, comments or answers itself. Besides these, only what writes the content of a
# request and what decides about access.
READS_ITEMS = {
    "ai/assistant/sight.py": "For the assistant: items and their comments, only in projects read through a role",
    "auto/actions.py": "Activity for actions on ordinary project items after the author and destination checks",
    "auto/events.py": "Published work items of places.projects() only, which excludes every queue",
    "auto/flow/comments.py": "The comment a flow starts with, on an item of a project that its author may open",
    "auto/flow_views.py": "Names of the items of runs, after visible_issue_ids",
    "auto/kinds.py": "Relation targets within the selected project, refused on department requests",
    "auto/views.py": "Project run links after visible_issue_ids; request links go through visible_to",
    "ins/overview.py": "How many tasks each project has, only projects where roles are held, so never requests",
    "core/notify.py": "The project of an item, after `can_open`, and the items of a project whose notices are deleted",
    "items/field_files.py": "Clears attachment names from history when private field values release their files",
    "items/plane_lists.py": "Subqueries to narrow the caller's existing list to a selected group",
    "items/team_work.py": "Tasks in readable projects and history on authorized task and request assignments",
    "items/status_sets.py": "Moves and records states for projects on a shared set, never a department queue",
    "items/query/__init__.py": "Tests a filter on one item after the service has checked its visibility",
    "items/views/task_types.py": "Sets the type of an item under a readable project after a write access check",
    "items/item_values.py": "Items of projects the person may read, and the number of related ones they can open",
    "items/formulas.py": "Items of projects, never a queue, to store formula results; people read them through values",
    "items/exports.py": "Items of projects where the person is an active member, never a queue, for an export file",
    "items/imports/plan.py": "Titles and numbers in the project that the person imports into, and what they may link",
    "items/imports/work.py": "The work items that an import made, by the IDs it wrote, to tell which ones changed",
    "items/views/imports.py": "The work items of the person's own import that an undo left, in a project they write in",
    "items/load_seed.py": "Made-up items of the load test, only in its own projects, which are never a queue",
    "items/meetings.py": "One item of a project read through a role, never a request, to make it a meeting",
    "items/meeting_upkeep.py": "The two dates of items that have a meeting, by their IDs; it shows nothing",
    "items/calendly/reading.py": "The two dates of the Meetings it made from Calendly, by their IDs; it shows nothing",
    "org/management/commands/pz_e2e_seed.py": "Seeds ordinary projects only on the disposable browser test database",
    "org/gate/audit_actions.py": "The numbers of the items that Plane has deleted in a project of the caller",
    "org/emergency.py": "The item with a number, only in projects where roles are held, so never a request",
    "org/views/item_media.py": "A picture of a comment on the one item with current emergency access",
    "org/views/item_view.py": "The item that `org/emergency.py` found and what belongs to it, after `can_open`",
    "proj/tpl/runs.py": "What a template run made, by the IDs it wrote, and its top item in projects its creator reads",
    "proj/tpl/capture.py": "The work item or cycle saved as a template, with what below it the person may read",
    "proj/tpl/schedules.py": "Whether the top item that a schedule made is finished, by the ID it wrote; shows nothing",
    "proj/time_entries.py": "Items of projects read through a role and requests that the person resolves, to log time",
    "items/plane_create.py": "Items that a template or an import has just made, by their IDs, to see if they changed",
    "items/effort.py": "Items of projects read through a role, never a request, to say how long they should take",
    "proj/workload.py": "Items of projects, never a queue: named only where the viewer reads, otherwise hours alone",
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
@pytest.mark.parametrize("model", [Request, Step, Assignment, Decision, Target, Rating])
def test_requests_are_not_read_without_saying_who_asks(model, ask):
    with pytest.raises(UnscopedAccess):
        ask(model.objects)


def test_who_reads_all_of_them_is_on_the_list():
    assert files_with(r"\.system\(") == set(UNSCOPED)
    assert files_with(r"_(base|default)_manager", "req") == set()


def test_who_reads_items_is_on_the_list():
    found = files_with(r"\b(Issue|IssueComment|IssueActivity|Value)\.(_\w+_manager|\w*objects)\b")
    assert {name for name in found if not name.startswith(MAY_READ_ITEMS)} == set(READS_ITEMS)


def test_who_reads_the_files_of_requests_is_on_the_list():
    assert files_with(r"\bFileAsset\.", "req") == {"req/content/files.py"}
    assert files_with(r"import (\w+, )*files\b|content\.files", "req") - {"req/portal.py"} == {
        *("req/activity.py", "req/views/comments.py", "req/views/files.py"),
        *("req/service/comments.py", "req/service/drafts.py", "req/service/files.py", "req/service/submit.py"),
        *("req/service/purge.py", "req/jobs.py"),
    }


def test_one_place_changes_the_status():
    """A draft begins with one. After that it is never only a column: Plane's state and the history go with it."""
    assert files_with(r"\.status(_id)?\s*=(?!=)|update\([^)]*\bstatus", "req") == {"req/service/base.py"}
