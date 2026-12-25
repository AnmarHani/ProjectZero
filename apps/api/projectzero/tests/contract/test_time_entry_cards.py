# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import csv
import io
import json
from datetime import date
from types import SimpleNamespace
from urllib.parse import quote

import pytest
from django.utils import timezone

from projectzero.proj.time_models import TimeEntry
from projectzero.tests.desk import caller, person
from projectzero.tests.give import give, take
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards", "time_tracking")]

HOURS = {"fn": "sum", "key": "logged_hours"}
REPORT = {"source": "time_entries", "measures": [HOURS, {"fn": "count"}], "group_by": {"key": "user_id"}}
LAYOUT = {"x": 0, "y": 0, "w": 6, "h": 4}


@pytest.fixture
def logs(workspace, make_user):
    def item(identifier):
        project = Project.objects.create(name=identifier, identifier=identifier, workspace=workspace, network=0)
        state = State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#60646C")
        return Issue.objects.create(name=f"Work in {identifier}", project=project, state=state, priority="high")

    visible, hidden = item("FIRST"), item("SECOND")
    sara = make_user("sara@example.com", display_name="Sara")
    omar = make_user("omar@example.com", display_name="Omar")
    huda = make_user("huda@example.com", display_name="Huda")
    give(sara, "editor", {"project": visible.project_id})
    give(sara, "editor", {"project": hidden.project_id})
    grant = give(omar, "editor", {"project": visible.project_id})
    give(huda, "editor", {"project": hidden.project_id})

    def entry(issue, user, minutes, day, **extra):
        return TimeEntry.objects.create(
            issue=issue, user=user, entry_date=date(2026, 1, day), minutes=minutes, note="Private note", **extra
        )

    entry(visible, sara, 90, 7)
    entry(visible, sara, 30, 8)
    own = entry(visible, omar, 45, 8)
    entry(hidden, huda, 120, 8)
    entry(visible, sara, 0, 8, started_at=timezone.now())
    entry(visible, omar, 0, 8, started_at=timezone.now(), paused_at=timezone.now())
    owner = caller(sara)
    page = owner("POST", "dashboards/", {"name": {"en": "Time"}}).json()
    path = f"dashboards/{page['id']}/"
    sharing = {"view": [person(omar)], "edit": []}
    assert owner("PATCH", path, {"sharing": sharing}).status_code == 200
    made = owner("POST", path + "cards/", {"kind": "table", "spec": REPORT, "layout": LAYOUT})
    assert made.status_code == 201
    return SimpleNamespace(
        owner=owner,
        author=sara,
        reader=caller(omar),
        path=path,
        card=f"{path}cards/{made.json()['id']}/",
        issue=visible,
        own=own,
        grant=grant,
    )


def test_totals_drill_and_csv_use_the_viewers_current_projects(logs):
    assert logs.owner("POST", logs.card + "data/", {}).json()["total"]["values"] == ["4.75", 4]
    result = logs.reader("POST", logs.card + "data/", {}).json()
    assert result["total"]["values"] == ["2.75", 3]
    assert [item["unit"] for item in result["measures"]] == ["hours", None]
    assert {row["label"]: row["values"] for row in result["groups"]} == {"Sara": ["2", 2], "Omar": ["0.75", 1]}
    response = logs.reader("POST", logs.card + "items/", {"group": {"key": str(logs.own.user_id)}})
    [row] = response.json()["results"]
    assert row["id"] == str(logs.own.id) and row["issue_id"] == str(logs.issue.id)
    assert row["logged_by"]["display_name"] == "Omar"
    assert row["minutes"] == 45 and row["entry_date"] == "2026-01-08"
    assert "note" not in row and b"Private note" not in response.content
    query = quote(json.dumps({"entry_date__gte": "2026-01-08"}))
    response = logs.reader("GET", f"{logs.card}data.csv?filters={query}")
    assert response.status_code == 200
    assert b"Private note" not in response.content and b"Huda" not in response.content
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert rows[-1][1:3] == ["1.25", "2"]
    take(logs.grant)
    assert logs.reader("POST", logs.card + "data/", {}).json()["total"]["values"] == [None, 0]
    assert logs.reader("POST", logs.card + "items/", {}).json()["results"] == []


def test_dashboard_date_range_card_location_and_visit_person_filter_do_not_include_sibling_entries(logs):
    shared = {"entry_date__range": "2026-01-08,2026-01-09"}
    assert logs.owner("PATCH", logs.path, {"filters": shared}).status_code == 200
    location = {"project_id__in": str(logs.issue.project_id)}
    spec = REPORT | {"filters": location, "group_by": {"key": "entry_date", "bucket": "day"}}
    # Logging time does not confer publication rights on a shared report that selects a project.
    assert logs.owner("PATCH", logs.card, {"spec": spec}).status_code == 403
    give(logs.author, ["project.reports.create"], {"project": logs.issue.project_id})
    assert logs.owner("PATCH", logs.card, {"spec": spec}).status_code == 200
    assert logs.owner("POST", logs.card + "data/", {}).json()["total"]["values"] == ["1.25", 2]
    body = {"filters": {"and": [{"priority__in": "high"}, {"user_id__in": "@me"}]}}
    result = logs.reader("POST", logs.card + "data/", body).json()
    assert result["total"]["values"] == ["0.75", 1]
    assert result["groups"][0]["key"] == "2026-01-08"
    page = logs.reader("POST", logs.card + "items/", body | {"group": {"key": "2026-01-08"}}).json()
    assert [row["id"] for row in page["results"]] == [str(logs.own.id)]
    assert logs.reader("POST", logs.card + "data/", {"filters": {"entry_date__lte": "invalid"}}).json()["error"]


def test_person_and_item_conditions_can_mix_without_widening_scope(logs):
    tree = {"or": [{"priority__in": "low"}, {"not": {"user_id__in": "@me"}}]}
    spec = REPORT | {
        "group_by": {"key": "project_id"},
        "filters": tree,
        "measures": [{"fn": "avg", "key": "logged_hours"}],
    }
    result = logs.reader("POST", "dashboards/preview/", {"kind": "bar", "spec": spec}).json()
    assert result["total"]["values"] == ["1"]
    assert [row["label"] for row in result["groups"]] == ["FIRST"]
    calendar = {"source": "time_entries", "date_key": "entry_date"}
    days = logs.reader("POST", "dashboards/preview/?month=2026-01", {"kind": "calendar", "spec": calendar}).json()
    assert days["days"] == {"2026-01-07": 1, "2026-01-08": 2}
    invalid = {"kind": "task_list", "spec": {"source": "time_entries"}, "layout": LAYOUT}
    assert logs.owner("POST", logs.path + "cards/", invalid).status_code == 422
