# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json

import pytest

from projectzero.tests.canary.allow import ALLOW
from projectzero.tests.canary.sweep import leaks

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("automations", "security")]


def test_automations_are_visible_only_to_their_managers(canary, ask_all):
    answers = ask_all(only=lambda person, call: call.route.startswith("api/pz/automation/"))
    assert answers
    assert not leaks(canary, answers)
    for (person, call), answer in answers.items():
        assert answer.status < 500, (person, call.name)
    for key, address in (
        ("flow_a", f"flows/{canary.ids['a'].flow}/"),
        ("flow_run_a", f"runs/{canary.ids['a'].flow_run}/"),
        ("approval_a", "approvals/"),
        ("connection_own", "connections/"),
        ("connection_q", "connections/"),
    ):
        for marker in (marker for marker, group in canary.markers.items() if group == key):
            assert {
                person
                for (person, call), answer in answers.items()
                if (call.method, call.url) == ("GET", f"/api/pz/automation/{address}") and marker in answer.body
            } == ALLOW[key], canary.fields[marker]
    for key in ("rule_a", "rule_q"):
        markers = [marker for marker, group in canary.markers.items() if group == key]
        assert len(markers) == 2
        for marker in markers:
            readers = {
                person
                for (person, call), answer in answers.items()
                if call.url == "/api/pz/automation/rules/" and marker in answer.body
            }
            assert readers == ALLOW[key]


def test_shared_meeting_and_timeline_readers(canary, ask_all):
    answers = ask_all(
        only=lambda person, call: (
            call.route == "api/pz/timeline/" or (call.method == "GET" and call.route.endswith("/notes/"))
        )
    )
    assert answers
    assert not leaks(canary, answers)
    assert all(answer.status < 500 for answer in answers.values())
    agenda = next(marker for marker, field in canary.fields.items() if field == "personal_meeting: agenda")
    assert {person for (person, call), answer in answers.items() if agenda in answer.body} == ALLOW["personal_meeting"]


def test_department_options_and_run_history_are_private(canary, ask_all):
    ids = canary.ids["q"]
    options = f"/api/pz/automation/options/?department={ids.department}"
    history = f"/api/pz/automation/rules/{ids.department_rule}/runs/"
    answers = ask_all(only=lambda person, call: call.method == "GET" and call.url in (options, history))
    for url in (options, history):
        successful = {
            person: answer for (person, call), answer in answers.items() if call.url == url and answer.status == 200
        }
        assert successful.keys() == ALLOW["rule_q"]
        for answer in successful.values():
            data = json.loads(answer.body)
            if url == options:
                assert ids.request_type in {row["id"] for row in data["types"]}
            else:
                [run] = data["results"]
                assert run["item"] == {"id": ids.request, "ref": ids.request_number}
