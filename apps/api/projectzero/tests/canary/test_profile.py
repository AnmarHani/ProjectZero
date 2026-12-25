# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta

import pytest

from projectzero.tests.canary.test_totals import _remove_project
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("security")]


def test_profile_projects_are_stable_without_the_hidden_queue(canary, clients):
    client = clients["member_of_both_projects"]
    url = f"/api/workspaces/{canary.workspace.slug}/user-profile/{canary.ids['a'].person}/"

    def profile():
        response = client.get(url)
        assert response.status_code == 200
        return response.json()

    a, b = canary.ids["a"].project, canary.ids["b"].project
    before = profile()
    _remove_project(canary.ids["q"].project)
    assert profile() == before

    projects = before["project_data"]
    assert [row["id"] for row in projects] == [b, a]
    counts = ("created_issues", "assigned_issues", "completed_issues", "pending_issues")
    assert {row["id"]: tuple(row[key] for key in counts) for row in projects} == {a: (3, 1, 0, 1), b: (0, 0, 0, 0)}

    # The newest project comes first, with a stable tie-breaker for equal creation times.
    project_a = Project.objects.filter(pk=a)
    project_a.update(created_at=canary.project_b.created_at + timedelta(days=1))
    assert [row["id"] for row in profile()["project_data"]] == [a, b]
    project_a.update(created_at=canary.project_b.created_at)
    assert [row["id"] for row in profile()["project_data"]] == sorted([a, b])
