# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811 (an imported pytest fixture)

"""The sweep for a service account that edits in project A. It is a program without a person: what it may open is what
its role opens there. Nothing that is open to everybody who works here is open to it for that reason."""

import pytest
from django.test import Client

from projectzero.org.tokens import v1
from projectzero.tests.canary.calls import COUNT_ROUTES
from projectzero.tests.canary.sweep import ask, leaks
from projectzero.tests.canary.test_tokens import changed_without, failed, public_calls  # noqa: F401
from projectzero.tests.tokens import token

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("security")]

NAME = "service_account"
# What an editor of project A sees, without anything that is for a person by name.
SEES = {"item_a", "client_a", "field_open", "folder_a", "home_a", "template_in_project", "service_account"}
# Whoever may open a project finds it in its department.
NAMED_THERE = {
    "GET api/pz/tree/": {"department_a: department"},
    "GET api/pz/departments/<uuid:department_id>/home/": {"department_a: department"},
}


def test_a_service_account_knows_of_its_project_and_nothing_else(canary, clients, public_calls):
    _, secret = token(canary.people[NAME])
    client = Client(raise_request_exception=False, headers={"Authorization": f"Bearer {secret}"})
    answers = {call: ask(client, public) for call, public in public_calls.items()}
    allowed = {key: {NAME} if key in SEES else set() for key in canary.markers.values()}
    found = leaks(canary, {(NAME, call): answer for call, answer in answers.items()}, allowed)
    shown = {call: fields - NAMED_THERE.get(call, set()) for (_, call), fields in found.items()}
    assert {call: fields for call, fields in shown.items() if fields} == {}
    assert failed(answers) == set()
    seen = {key for marker, key in canary.markers.items() if any(marker in answer.body for answer in answers.values())}
    assert SEES <= seen

    reads = {call: answer for call, answer in answers.items() if v1.ROWS[call.route, call.method].level == "read"}
    changed = {name for name, _ in changed_without(canary.ids["b"].project, client, public_calls, reads)}
    assert {name for name in changed if ("*", name) not in COUNT_ROUTES} == set()
