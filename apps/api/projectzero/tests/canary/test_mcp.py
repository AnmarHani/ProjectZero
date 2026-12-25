# SPDX-License-Identifier: AGPL-3.0-only

"""The sweep for agents: every tool with every kind of thing, for every kind of person, and with tokens that may do
less. No marker may come back to a person who is not on its list, and nothing may depend on what is closed.

The answers are few, so it asks in this one process."""

import json

import pytest
from django.db import transaction

from projectzero.core.errors import Refused
from projectzero.mcp.tools import TOOLS
from projectzero.mcp.tools.kinds import HANDLERS
from projectzero.tests.agent import Agent
from projectzero.tests.canary.allow import ALLOW, NAMED_THERE
from projectzero.tests.canary.sweep import Answer, leaks
from projectzero.tests.canary.test_tokens import INSIDE, PERSON
from projectzero.tests.canary.test_totals import _remove_project
from projectzero.tests.tokens import token

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("security")]

# What the tools ask for one after another, such as all projects of a person, is more than a minute allows.
MANY = 1_000_000
# How the things without a code of their own are read, by the IDs of the fixture.
REFS = [
    ("doc", "doc:{identifier}/{page}"),
    ("doc", "doc:{identifier}/{private_page}"),
    ("form", "form:{form}"),
    ("dashboard", "dashboard:{dashboard}"),
    ("dashboard", "dashboard:{dashboard_shared}"),
    ("meeting", "meeting:{calendar_meeting}"),
    ("request_type", "request_type:{request_type}"),
]


class Ask:
    """One call of a tool, named the way that `leaks` and its lists name a call."""

    def __init__(self, tool, given):
        self.tool, self.given = tool, given
        self.name = f"{tool} {json.dumps(given, sort_keys=True)}"

    def __repr__(self):
        return self.name


def _asks(canary):
    """Everything in both projects and in the queue."""
    found = [Ask("read", {"ref": "me"}), Ask("look_up_api", {"words": "work items of a project"})]
    codes = [canary.ids[side].identifier for side in ("a", "b")]
    for kind in HANDLERS["find"]:
        found.append(Ask("find", {"kind": kind}))
        found.append(Ask("find", {"kind": kind, "in": "to_resolve"}))
        found += [Ask("find", {"kind": kind, "in": code}) for code in codes]
        found += [Ask("find", {"kind": kind, "in": canary.ids[side].item_number}) for side in ("a", "b")]
        found.append(Ask("find", {"kind": kind, "in": f"form:{canary.ids['a'].form}"}))
    for kind in HANDLERS["report"]:
        found.append(Ask("report", {"kind": kind}))
        places = [
            *codes,
            f"form:{canary.ids['a'].form}",
            *(canary.ids["a"].__dict__[f"dashboard{end}"] for end in ("", "_shared")),
        ]
        found += [Ask("report", {"kind": kind, "in": str(place)}) for place in places]
    for side in ("a", "b", "q"):
        ids = canary.ids[side]
        found.append(Ask("read", {"ref": ids.item_number}))
        found.append(Ask("read", {"ref": ids.identifier, "kind": "project"}))
        found += [Ask("read", {"ref": ref.format(**vars(ids)), "kind": kind}) for kind, ref in REFS]
        found.append(Ask("change", {"ref": ids.item_number, "title": "Changed", "fields": {"status": "Nowhere"}}))
        found.append(Ask("comment", {"ref": ids.item_number, "text": "Seen"}))
        found.append(
            Ask("create", {"kind": "work_item", "in": ids.identifier, "title": "New", "fields": {"assignees": "x"}})
        )
        found.append(Ask("call_api", {"method": "GET", "path": f"projects/{ids.identifier}/work-items"}))
        found.append(Ask("call_api", {"method": "GET", "path": f"projects/{ids.project}/work-items"}))
        delete = {"method": "DELETE", "path": f"projects/{ids.project}/work-items/{ids.issue}", "agreed": True}
        found.append(Ask("call_api", delete))
    ids = canary.ids["a"]
    for number in (
        ids.request_number,
        ids.request_draft_number,
        ids.request_waiting_number,
        ids.request_by_resolver_number,
    ):
        found.append(Ask("read", {"ref": number, "kind": "request"}))
        found.append(Ask("comment", {"ref": number, "text": "Seen"}))
    for id in (ids.request, ids.request_draft, ids.request_waiting, ids.request_by_resolver):
        found.append(Ask("read", {"ref": id, "kind": "request"}))
    for id in (ids.assignment, ids.later_assignment):
        found.append(Ask("change", {"ref": f"approval:{id}", "fields": {"decision": "approve"}}))
    return found


def _ask(call, one):
    with transaction.atomic():
        answer = call.ask("tools/call", {"name": one.tool, "arguments": one.given})
        transaction.set_rollback(True)
    return Answer(answer.status_code, answer.content.decode(), str(answer.headers))


@pytest.fixture
def agent_of(canary, clients, settings):
    """`clients` makes the person."""
    settings.PZ_TOKEN_CALLS_PER_MINUTE = MANY

    def sign_in(person, areas=None, places=None):
        return Agent(token(canary.people[person], areas, places)[1])

    return sign_in


def _shown(canary, person, answers, allowed=ALLOW):
    found = leaks(canary, {(person, one): answer for one, answer in answers.items()}, allowed)
    named = {field for (who, _), fields in NAMED_THERE.items() if who == person for field in fields}
    return {place: kept for place, fields in found.items() if (kept := fields - named)}


def _seen(canary, answers):
    return {key for marker, key in canary.markers.items() if any(marker in one.body for one in answers.values())}


def _worked(answer):
    return '"isError":false' in answer.body.replace(" ", "")


def test_no_tool_shows_anybody_what_they_may_not_see(canary, clients, agent_of):
    wrong, broken, seen, opened, without = {}, {}, set(), set(), set()
    for person in clients:
        if canary.people.get(person) is None:
            continue  # Nobody is signed in.
        try:
            call = agent_of(person)
        except Refused:
            without.add(person)
            continue
        answers = {one: _ask(call, one) for one in _asks(canary)}
        wrong |= {(person, place): fields for place, fields in _shown(canary, person, answers).items()}
        broken |= {(person, one.name): answer.status for one, answer in answers.items() if answer.status != 200}
        broken |= {
            (person, one.name): "failed" for one, answer in answers.items() if "The server failed" in answer.body
        }
        seen |= _seen(canary, answers)
        opened |= {one.given.get("kind") for one, answer in answers.items() if one.tool == "read" and _worked(answer)}
    assert wrong == {}
    assert broken == {}
    assert without == {"deactivated_person"}
    # It did look: each kind was opened by somebody, and what they hold came back.
    assert opened >= HANDLERS["read"].keys() - {"me", "work_item"}
    assert seen >= {"item_a", "item_b", "own_a", "request_open", "form", "dashboard_private", "dashboard_shared"}


def test_an_agent_for_one_project_knows_of_no_other(canary, agent_of):
    a, b = canary.ids["a"], canary.ids["b"]
    call = agent_of(PERSON, places=[{"project": a.project}])
    allowed = {key: people if key in INSIDE else set() for key, people in ALLOW.items()}
    answers = {one: _ask(call, one) for one in _asks(canary)}
    assert _shown(canary, PERSON, answers, allowed) == {}
    assert "item_a" in _seen(canary, answers)
    # Nor does a number or an error change when there is no other project.
    with transaction.atomic():
        _remove_project(b.project)
        after = {one: _ask(call, one) for one in answers}
        transaction.set_rollback(True)
    assert {one.name for one in answers if answers[one].body != after[one].body} == set()


@pytest.mark.parametrize("area", ["work", "docs", "requests", "forms", "dashboards", "time", "meetings", "people"])
def test_an_agent_with_one_area_that_reads_changes_nothing(canary, agent_of, area):
    call = agent_of(PERSON, {area: "read"})
    offered = call.tools()
    assert offered.keys() <= {"find", "read", "report", "look_up_api", "call_api"}
    assert all(tool["annotations"]["readOnlyHint"] for tool in offered.values())
    answers = {one: _ask(call, one) for one in _asks(canary) if one.tool in ("create", "change", "comment", "call_api")}
    for one, answer in answers.items():
        if one.tool != "call_api" or one.given["method"] != "GET":
            assert not _worked(answer), one.name


def test_every_tool_is_asked(canary):
    asked = {one.tool for one in _asks(canary)}
    assert asked == TOOLS.keys()
    assert {one.given["kind"] for one in _asks(canary) if one.tool == "find"} == HANDLERS["find"].keys()
    assert {one.given["kind"] for one in _asks(canary) if one.tool == "report"} == HANDLERS["report"].keys()
