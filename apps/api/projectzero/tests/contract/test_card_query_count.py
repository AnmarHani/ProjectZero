# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Bound the entire saved-card request, including dashboard permissions and group labels."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from projectzero.items.field_models import Value
from projectzero.tests.contract.test_card_data import org  # noqa: F401
from projectzero.tests.give import give
from plane.db.models import Issue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("speed", "security")]


@pytest.mark.parametrize(
    "kind, key, ceiling",
    [
        ("number", None, 20),
        ("progress", None, 17),
        ("bar", "priority", 18),
        ("line", "created_at", 19),
        ("table", "project_id", 22),
        ("pie", "state_id", 20),
    ],
)
def test_query_count_for_one_and_many_groups(org, kind, key, ceiling):  # noqa: F811
    post = org.call["Sara"]
    board = post("POST", "dashboards/", {"name": {"en": "Query count"}}).json()
    path = f"dashboards/{board['id']}/cards/"
    spec = {"source": "work_items", "measures": [{"fn": "count"}]}
    if kind in ("number", "table"):
        spec["measures"] = [{"fn": "sum", "key": f"customproperty_{org.score.pk}"}]
    if key:
        spec["group_by"] = {"key": key, "bucket": "week" if kind == "line" else None}
    if kind == "progress":
        spec["target"] = 60
    card = post(
        "POST",
        path,
        {
            "title": kind,
            "kind": kind,
            "layout": {"x": 0, "y": 0, "w": 4, "h": 3},
            "spec": spec,
        },
    ).json()
    url = f"{path}{card['id']}/data/"

    def measure(count, groups, total):
        with CaptureQueriesContext(connection) as captured:
            result = post("POST", url, {"filters": {}, "refresh": True}).json()
        assert result["error"] is None
        assert result["total"]["count"] == count
        assert result["total"]["values"] == [str(total) if kind in ("number", "table") else count]
        if groups:
            assert len(result["groups"]) == groups
        return len(captured)

    first_groups = {"priority": 2, "state_id": 1, "project_id": 1}.get(key)
    measure(3, first_groups, 40)  # Populate global settings caches before comparing requests.
    small = measure(3, first_groups, 40)
    for index in range(8):
        Issue.objects.create(project=org.proj_a, state=org.state_a, name=f"Extra {index}", priority="urgent")
    wider = measure(11, 3 if key == "priority" else first_groups, 40)
    give(org.sara, "editor", {"project": org.proj_b.id})
    expanded = measure(14, {"priority": 3, "state_id": 2, "project_id": 2}.get(key), 80)
    assert small == wider == expanded
    assert expanded <= ceiling


def test_grouped_custom_measures_keep_one_value_per_item(org):  # noqa: F811
    first = Issue.objects.get(project=org.proj_a, name="PRJA-0")
    second = Issue.objects.get(project=org.proj_a, name="PRJA-1")
    low = Issue.objects.get(project=org.proj_a, name="PRJA-2")
    zero = Issue.objects.create(project=org.proj_a, state=org.state_a, name="Zero score", priority="urgent")
    Value.objects.create(issue=zero, field=org.score, value_number=0)
    Value.objects.create(issue=low, field=org.score, value_number=None)
    Value.objects.filter(issue=second, field=org.salary).delete()
    # Only position zero is valid for a scalar field. A stray stored position must not multiply item rows.
    Value.objects.create(issue=first, field=org.score, position=1, value_number=9000)

    def report(second_field):
        response = org.call["Sara"](
            "POST",
            "dashboards/preview/",
            {
                "kind": "table",
                "spec": {
                    "source": "work_items",
                    "group_by": {"key": "priority"},
                    "measures": [
                        {"fn": "sum", "key": f"customproperty_{org.score.id}"},
                        {"fn": "max", "key": f"customproperty_{second_field.id}"},
                    ],
                },
            },
        )
        assert response.status_code == 200, response.json()
        result = response.json()
        assert result["error"] is None
        assert result["total"]["count"] == 4
        groups = {group["key"]: (group["values"], group["empty_count"]) for group in result["groups"]}
        return result["total"], groups

    total, groups = report(org.score)
    assert total["values"] == ["40", "30"]
    assert total["empty_count"] == 1
    assert groups == {"high": (["40", "30"], 0), "low": ([None, None], 1), "urgent": (["0", "0"], 0)}

    total, groups = report(org.salary)
    assert total["values"] == ["40", "500"]
    assert total["empty_count"] == 3
    assert groups == {"high": (["40", "500"], 1), "low": ([None, "200"], 1), "urgent": (["0", None], 1)}
