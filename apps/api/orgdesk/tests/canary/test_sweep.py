# SPDX-License-Identifier: AGPL-3.0-only

from collections import defaultdict

import pytest
from django.db import transaction
from django.test import RequestFactory

from orgdesk.core.errors import not_found_response
from orgdesk.core.job_models import Job
from orgdesk.org import changes
from orgdesk.org.gate.decisions import decision_for
from orgdesk.org.gate.disabled import P
from orgdesk.org.models import Department
from orgdesk.tests.canary.allow import ALLOW, KNOWN, NAMED_THERE
from orgdesk.tests.canary.calls import BROKEN, SKIPPED, swept_routes
from orgdesk.tests.canary.sweep import ask, leaks
from plane.db.models import Notification, ProjectMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("NFR-03")]

SIGNED_OUT = {"anonymous", "deactivated_person"}


def test_every_address_that_returns_content_is_called(calls):
    swept = {f"{method} {route}" for route, method, _ in swept_routes()}
    assert swept - {call.name for call in calls} == set(SKIPPED)
    print(f"{len(swept) - len(SKIPPED)} addresses swept with {len(calls)} calls")


def test_nobody_sees_what_is_closed_to_them(canary, answers):
    found = leaks(canary, answers)
    closed = {place: fields - NAMED_THERE.get(place, set()) for place, fields in found.items() if place not in KNOWN}
    assert {place: fields for place, fields in closed.items() if fields} == {}, "Shown to someone who may not see it"
    assert {place: found.get(place, set()) & fields for place, fields in NAMED_THERE.items()} == NAMED_THERE, (
        "Not shown any more: remove it from NAMED_THERE in allow.py"
    )
    assert set(KNOWN) - set(found) == set(), "Closed by now: remove these from KNOWN in allow.py"


def test_the_sweep_would_notice(canary, answers):
    """Every marker is shown to somebody who may see it, so a field that no call reads is not taken for closed."""
    missing = {marker: field for marker, field in canary.fields.items() if ALLOW[canary.markers[marker]]}
    for (person, _), answer in answers.items():
        if "CANARY-" in answer.body or "CANARY-" in answer.headers:
            for marker in [m for m in missing if m in answer.body or m in answer.headers]:
                if person in ALLOW[canary.markers[marker]]:
                    del missing[marker]
    assert sorted(missing.values()) == []


def test_a_closed_project_looks_like_one_that_does_not_exist(answers):
    body = not_found_response(RequestFactory().get("/")).content.decode()
    different = defaultdict(set)
    for (person, call), answer in answers.items():
        names_a_project = decision_for(call.route, call.method).kind == "project" or call.route.startswith(P)
        if not names_a_project or person in ALLOW[f"item_{call.side}"]:
            continue
        expected = answer.status == 401 if person in SIGNED_OUT else (answer.status, answer.body) == (404, body)
        if not expected:
            different[call.name].add((person, answer.status))
    assert dict(different) == {}


@pytest.mark.fr("FR-04.13")
def test_a_closed_request_looks_like_one_that_does_not_exist(canary, answers):
    """Asked for by its ID or its number, read or changed."""
    body, ids = not_found_response(RequestFactory().get("/")).content.decode(), canary.ids["q"]
    requests = {
        "request_open": (ids.request, ids.request_number),
        "request_draft": (ids.request_draft, ids.request_draft_number),
        "request_waiting": (ids.request_waiting, ids.request_waiting_number),
        "request_by_resolver": (ids.request_by_resolver, ids.request_by_resolver_number),
    }
    different, asked = defaultdict(set), defaultdict(set)
    for (person, call), answer in answers.items():
        if not call.route.startswith("api/od/requests/<"):
            continue
        [which] = [key for key, refs in requests.items() if call.url.split("/")[4] in refs]
        asked[call.name].add(which)
        if person in ALLOW[which]:
            continue
        expected = answer.status == 401 if person in SIGNED_OUT else (answer.status, answer.body) == (404, body)
        if not expected:
            different[call.name].add((person, which, answer.status))
    assert dict(different) == {}
    for (person, call), answer in answers.items():
        if call.route.startswith("api/od/approvals/<") and person not in SIGNED_OUT:
            is_asked = person == "approver" and ids.assignment in call.url
            assert (answer.status, answer.body) == (404, body) or is_asked and answer.status == 200, (person, call)
    names = {f"{method} {route}" for route, method, _ in swept_routes() if route.startswith("api/od/requests/<")}
    assert asked == {name: set(requests) for name in names}, "each address for each request"


@pytest.mark.fr("FR-14.2")
def test_a_notice_holds_nothing_that_was_written_in_a_request(canary):
    """Nor does the email. Of the markers they have only the names of types and steps, each for who may read it."""
    ours = Notification.objects.filter(data__od__kind__startswith="request.").select_related("receiver")
    stored = [(row.receiver.email, str([row.title, row.data])) for row in ours]
    stored += [(job.payload["to"], str(job.payload)) for job in Job.objects.filter(kind="core.email")]
    person_with = {user.email: name for name, user in canary.people.items()}
    shown = {(person_with[to], marker) for to, text in stored for marker in canary.markers if marker in text}
    assert {canary.fields[marker] for _, marker in shown} == {
        "type_published: request type",
        "type_with_steps: request type with steps",
        "request_waiting: first step",
    }
    assert [pair for pair in shown if pair[0] not in ALLOW[canary.markers[pair[1]]]] == []


def test_no_call_breaks_the_server(answers):
    assert {call.name for (_, call), answer in answers.items() if answer.status >= 500} == set(BROKEN)


@pytest.mark.parametrize("side", ["a", "q"])
def test_the_sweep_fails_when_a_person_gets_in(canary, clients, calls, side):
    """The self-test: one membership too many must be found, with the address and the field. For the queue, as if it
    were an ordinary project."""
    person, project = "unrelated_employee", canary.ids[side].project
    with transaction.atomic():
        with changes.automatic():
            Department.objects.filter(queue_project=project).update(queue_project=None)
        ProjectMember.objects.create(project_id=project, member=canary.people[person], role=15)
        answers = {(person, call): ask(clients[person], call) for call in calls if call.side == side}
        transaction.set_rollback(True)
    address = "GET api/workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:pk>/"
    assert {f"item_{side}: item", f"item_{side}: item, description"} <= leaks(canary, answers)[person, address]
