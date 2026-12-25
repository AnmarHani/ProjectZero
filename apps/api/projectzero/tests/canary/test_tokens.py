# SPDX-License-Identifier: AGPL-3.0-only

"""The sweep for programs: the same calls at the public addresses, with three tokens of the person who works in both
projects. One may do everything, one only reads work items, and one is limited to project A.

It asks in this one process and not in copies of the database, because three are few.
"""

import json
from collections import defaultdict
from functools import cache

import pytest
from django.db import transaction
from django.test import Client
from django.urls.resolvers import RoutePattern

from projectzero.api.reference import names, operations, shapes
from projectzero.org.tokens import addresses, v1
from projectzero.org.tokens.areas import AREAS
from projectzero.tests.canary.allow import ALLOW, NAMED_THERE
from projectzero.tests.canary.calls import BROKEN
from projectzero.tests.canary.sweep import ask, leaks
from projectzero.tests.canary.test_totals import _remove_project, steady
from projectzero.tests.tokens import token

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("security")]

PERSON = "member_of_both_projects"
# What a token of theirs that is limited to project A may still show.
INSIDE = {"item_a", "field_open", "folder_a", "service_account"}
# area -> how the fields begin that it shows without any other. The longest beginning counts.
OWNERS = {
    "work": ("item_", "own_a: private view", "own_a: overview view", "own_a: draft", "view_", "field_"),
    "docs": ("item_a: page", "item_a: earlier page", "own_a: private page"),
    "requests": ("request_", "type_", "private_note", "note_on_", "field_department"),
    "forms": ("form: ", "form_answer"),
    "dashboards": ("dashboard_", "legacy_dashboard_"),
    "time": ("item_a: time note", "money_a"),
    "meetings": ("item_a: meeting_", "personal_meeting"),
    "templates": ("template_",),
    "automations": ("flow_a", "rule_"),
    "clients": ("client_",),
    "people": ("invitation: ",),
    "personal": ("own_a: personal task", "own_a: quick link", "own_a: note to self"),
}
# Names that say where something is or whom it is shared with. Any area may show them to who may know them.
PLACES = {
    "item_a: project name",
    "item_b: project name",
    "department_a: department",
    "department_b: department",
    "team_a: team",
    "team_b: team",
    "service_account: name of the account",
    "folder_a: folder",
    "folder_q: folder, name_en",
    "folder_q: folder, name_ar",
}
# A meeting is a work item, and is called like it.
NAMED_BY = {"meetings": {"item_a: item"}}


@pytest.fixture
def program(canary, clients):
    """`clients` makes the person."""

    def sign_in(areas=None, places=None, person=PERSON):
        _, secret = token(canary.people[person], areas, places)
        return Client(raise_request_exception=False, headers={"Authorization": f"Bearer {secret}"})

    return sign_in


@cache
def _pattern(route):
    return RoutePattern(route, is_endpoint=True)


def _public(call):
    """The same call, as a program makes it."""
    path, mark, query = call.url.partition("?")
    values = _pattern(call.route).match(path[1:])[2]
    public = v1.ROWS[call.route, call.method].public
    path = addresses._PARAMETER.sub(lambda found: str(values[found[2]]), public)
    return call._replace(url=f"/{v1.PREFIX}{path}/{mark}{query}")


@pytest.fixture
def public_calls(calls):
    """{call: the same for programs}"""
    return {call: _public(call) for call in calls if (call.route, call.method) in v1.ROWS}


def _shown(canary, answers, inside=None):
    allowed = ALLOW if inside is None else {key: ALLOW[key] if key in inside else set() for key in ALLOW}
    found = leaks(canary, {(PERSON, call): answer for call, answer in answers.items()}, allowed)
    named = {place: fields - NAMED_THERE.get(place, set()) for place, fields in found.items()}
    return {place: fields for place, fields in named.items() if fields}


def _seen(canary, answers):
    return {key for marker, key in canary.markers.items() if any(marker in answer.body for answer in answers.values())}


def changed_without(project, client, public_calls, answers):
    """The calls that get another answer when this project does not exist."""
    with transaction.atomic():
        _remove_project(project)
        changed = {
            (call.name, call.url)
            for call, before in answers.items()
            if (after := ask(client, public_calls[call]))
            and (after.status, steady(after.body, call)) != (before.status, steady(before.body, call))
        }
        transaction.set_rollback(True)
    return changed


def failed(answers):
    return {call.name for call, answer in answers.items() if answer.status >= 500} - set(BROKEN)


def test_a_token_with_everything_shows_what_its_person_may_see(canary, calls, public_calls, program):
    client = program()
    answers = {call: ask(client, public) for call, public in public_calls.items()}
    assert _shown(canary, answers) == {}
    assert failed(answers) == set()
    assert {key for key, people in ALLOW.items() if PERSON in people} <= _seen(canary, answers)

    # The addresses inside are closed to it, and so is what no row names. That for agents has a sweep of its own.
    inside = {call.route: call for call in calls if call.route != v1.MCP}.values()
    assert {call.name for call in inside if ask(client, call).status != 403} == set()


def test_a_token_that_reads_work_does_nothing_else(canary, public_calls, program):
    client = program({"work": "read"})
    answers = {call: ask(client, public) for call, public in public_calls.items()}
    assert _shown(canary, answers) == {}
    assert failed(answers) == set()
    for call, answer in answers.items():
        row = v1.ROWS[call.route, call.method]
        given = row.level == "read" and set(row.areas) <= {"work"}
        if call.route == "api/pz/fields/" and "department" in call.url:
            given = False  # Those of a department are the questions of its requests.
        assert ("area_not_given" in answer.body) is not given, call.name


def test_the_reference_describes_every_answer(public_calls, program):
    """Programs are built from the reference alone, so an answer may not hold what it does not say. Run this one with
    `--learn` to add what is missing, and then `manage.py pz_api_reference`."""
    described = {f"{one['method']} {one['path']}": one for one in operations()}
    client, wrong = program(), defaultdict(set)
    for call, public in public_calls.items():
        answer = ask(client, public)
        row = v1.ROWS[call.route, call.method]
        if answer.status >= 300 or not answer.body.startswith(("{", "[")):
            continue
        said = {one["status"]: one for one in described[f"{row.method} {names.path_of(row)}"]["answers"]}
        if answer.status not in said:
            wrong[names.key_of(row)].add(f"status {answer.status}")
        elif schema := said[answer.status]["schema"]:
            wrong[names.key_of(row)] |= set(shapes.unknown(schema, json.loads(answer.body)))
    assert {key: sorted(some) for key, some in wrong.items() if some} == {}


def _area_of(field):
    """Where the longest beginning stands in `OWNERS`. None for what no area shows alone."""
    begins = {start: area for area, starts in OWNERS.items() for start in starts if field.startswith(start)}
    return begins and begins[max(begins, key=len)] or None


@pytest.mark.parametrize("person", ["member", "project_manager", "department_manager", "org_admin_no_other_grant"])
def test_each_area_alone_shows_nothing_of_another(canary, public_calls, program, person):
    """Only what reads, and only at the addresses that ask for one area."""
    shown, wrong = set(), defaultdict(set)
    for area in AREAS:
        client = program({area: "read"}, person=person)
        for call, public in public_calls.items():
            row = v1.ROWS[call.route, call.method]
            if row.level != "read" or row.areas != (area,):
                continue
            body = ask(client, public).body
            fields = {field for marker, field in canary.fields.items() if marker in body}
            shown |= fields
            wrong[area, call.name] |= {
                field for field in fields - PLACES - NAMED_BY.get(area, set()) if _area_of(field) != area
            }
    assert {place: fields for place, fields in wrong.items() if fields} == {}
    assert len({_area_of(field) for field in shown - PLACES}) > 1, "it did not look"


@pytest.mark.parametrize("kind", ["project", "department"])
def test_a_token_for_one_place_knows_of_no_other(canary, public_calls, program, kind):
    """Project A alone, and the department that it is in."""
    a, b = canary.ids["a"], canary.ids["b"]
    client = program(places=[{kind: getattr(a, kind)}])
    answers = {call: ask(client, public) for call, public in public_calls.items()}
    assert _shown(canary, answers, INSIDE) == {}
    assert failed(answers) == set()
    open_to_it = {call: answer for call, answer in answers.items() if v1.ROWS[call.route, call.method].limited}
    assert all("closed_to_limited" in answer.body for call, answer in answers.items() if call not in open_to_it)
    assert INSIDE <= _seen(canary, open_to_it)

    # Nor does a number, an ID or a status change when there is no other project.
    assert changed_without(b.project, client, public_calls, open_to_it) == set()
