# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


import json

import pytest
from django.test import Client

from projectzero.tests.contract.test_status_sets import board  # noqa: F401
from projectzero.tests.desk import refusal
from plane.db.models import Issue, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("statuses")]


def logged(user):
    client = Client()
    client.force_login(user)
    return client


def test_shared_set_write_and_blocked_read(board):  # noqa: F811
    path = f"/api/workspaces/northwind/projects/{board.project.id}/states/"
    owner = logged(board.admin)
    states = logged(board.reader).get(path)
    assert states.status_code == 200, states.content
    blocked = next(s for s in states.json() if s["name"] == "Blocked")
    assert blocked["group"] == "blocked" and State.objects.get(pk=blocked["id"]).group == "started"
    workspace = logged(board.reader).get("/api/workspaces/northwind/states/")
    assert workspace.status_code == 200, workspace.content
    assert [s["id"] for s in workspace.json() if s["group"] == "blocked"] == [blocked["id"]]
    data = {"name": "Testing", "group": "started", "color": "#056"}
    response = logged(board.manager).post(path, data, content_type="application/json")
    assert refusal(response) == (409, "statuses_come_from_a_set")
    assert response.json()["details"]["scope"]["kind"] == "organization"
    assert logged(board.reader).post(path, data, content_type="application/json").status_code == 403
    assert logged(board.plain).get(path).status_code == 404
    made = owner.post(path, data, content_type="application/json")
    assert made.status_code == 200, made.content
    one = path + made.json()["id"] + "/"
    assert owner.patch(one, {"name": "Review"}, content_type="application/json").status_code == 200
    assert owner.post(one + "mark-default/").status_code == 204
    assert State.objects.filter(name="Review", default=True).count() == 2
    assert owner.delete(one).status_code == 204
    assert not State.objects.filter(name="Review").exists()


def test_grouped_and_filtered_lists_split_blocked_from_started(board):  # noqa: F811
    for name in ["Blocked", "In Progress"]:
        state = State.objects.get(project=board.project, name=name)
        Issue.objects.create(project=board.project, state=state, name=name)
    path = f"/api/workspaces/northwind/projects/{board.project.id}/issues/"
    client = logged(board.manager)
    for group, expected in [("blocked", "Blocked"), ("started", "In Progress")]:
        for params in [
            {"state_group": group},
            {"filters": json.dumps({"state_group__in": group})},
            {"field_group": f"state__group:{group}"},
        ]:
            response = client.get(path, params)
            assert response.status_code == 200, response.content
            assert [r["name"] for r in response.json()["results"]] == [expected], params
    response = client.get(path, {"group_by": "state__group"})
    assert response.status_code == 200, response.content
    grouped = response.json()["results"]
    assert [r["name"] for r in grouped["blocked"]["results"]] == ["Blocked"]
    assert [r["name"] for r in grouped["started"]["results"]] == ["In Progress"]
