# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A focused pass for dashboard changes, including locations, copied templates and row-level answers."""

import json
from unittest.mock import patch

import pytest
from django.db import transaction
from django.test import override_settings

from projectzero.ins import cards
from projectzero.ins.dashboard_models import Dashboard
from projectzero.org import audience, changes
from projectzero.org.access import scoped
from projectzero.tests.canary.allow import ALLOW
from projectzero.tests.canary.sweep import leaks

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards", "security")]


def test_dashboard_answers_are_scoped_for_every_persona(canary, ask_all):
    answers = ask_all(only=lambda person, call: call.route.startswith(("api/pz/dashboards/", "api/pz/docs/")))
    assert answers
    assert leaks(canary, answers) == {}
    previews = set()
    for (person, call), answer in answers.items():
        assert answer.status < 500, (person, call.name)
        if call.route != "api/pz/dashboards/preview/" or answer.status != 200:
            continue
        body = json.loads(answer.body)
        source = json.loads(call.body)["spec"]["source"]
        if "customproperty_" in call.body:
            # The existing negative fixture tries to sum a manager-only text field.
            code = "bad_spec" if person in ALLOW["field_limited"] else "field_unavailable"
            assert body["error"]["code"] == code, (person, call.body)
            continue
        assert body["error"] is None, (person, call.body, body["error"])
        if source == "requests":
            counts = {"requester": 2, "resolver": 2, "approver": 1, "stand_in": 1, "org_admin_no_other_grant": 1}
            counts |= {"department_manager": 3, "manager_who_approves": 3}
            assert body["total"]["count"] == counts.get(person, 0), (person, call.body)
        if source == "pending_approvals":
            assert body["total"]["values"] == [int(person in ("approver", "stand_in"))], (person, call.body)
        if source == "meetings":
            # One shared personal appointment. The project appointment is cancelled.
            count = int(person in ALLOW["personal_meeting"])
            assert body["total"]["values"] == [count], (person, call.body)
        previews.add((body["kind"], source))
        if body["kind"] == "task_list":
            assert len(body["rows"]) == min(50, body["total"]["count"])
        elif body["kind"] == "calendar":
            assert sum(body["days"].values()) == body["total"]["count"]
    assert {
        ("task_list", "work_items"),
        ("task_list", "requests"),
        ("calendar", "work_items"),
        ("goal", "work_items"),
        ("bar", "time_entries"),
        ("number", "meetings"),
        ("number", "pending_approvals"),
        ("timeline", "work_items"),
        ("workload", "work_items"),
        ("workload", "time_entries"),
    } <= previews


@pytest.mark.feature("speed")
@pytest.mark.parametrize("source", ["work_items", "requests"])
def test_cached_dashboard_totals_belong_to_the_current_reader(canary, clients, source):
    """Run in one process so all the people share a real cache, even when the larger sweep runs in parallel."""
    counts = {"member": 0, "member_of_both_projects": 0, "requester": 2, "approver": 1, "department_manager": 3}
    if source == "work_items":
        counts = {name: scoped.work_items(canary.people[name].pk).queryset.count() for name in counts}
        assert counts["member_of_both_projects"] > counts["member"] > counts["requester"] == 0
    backend = {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": f"canary-{source}"}
    with transaction.atomic(), override_settings(CACHES={"default": backend}):
        with changes.automatic():
            readers = audience.make([{"kind": "person", "id": canary.people[name].pk} for name in counts])
        board = Dashboard.objects.create(
            name_en="Shared totals",
            owner=canary.people["member"],
            view_audience=readers,
        )
        widget = board.cards.create(
            kind="number",
            spec={"source": source, "measures": [{"fn": "count"}]},
            layout={"x": 0, "y": 0, "w": 4, "h": 3},
        )
        url = f"/api/pz/dashboards/{board.id}/cards/{widget.id}/data/"

        def load(reader, refresh=False):
            response = clients[reader].post(url, {"filters": {}, "refresh": refresh}, content_type="application/json")
            assert response.status_code == 200, (reader, response.content)
            result = response.json()
            assert result["error"] is None and result["total"]["count"] == counts[reader], (reader, result)
            return result

        with patch.object(cards, "compute", wraps=cards.compute) as compute:
            first = {reader: load(reader) for reader in counts}
            for reader in reversed(counts):
                assert load(reader) == first[reader]
            assert compute.call_count == len(counts)
            assert clients["unrelated_employee"].post(url, {}, content_type="application/json").status_code == 404
            load("member", refresh=True)
            assert compute.call_count == len(counts) + 1
            Dashboard.objects.filter(pk=board.pk).update(view_audience=None)
            assert clients["requester"].post(url, {}, content_type="application/json").status_code == 404
        transaction.set_rollback(True)
