# SPDX-License-Identifier: AGPL-3.0-only

from types import SimpleNamespace

import pytest

from projectzero.ins import titles

OPEN = {"state_group__in": "backlog,unstarted,started,blocked"}
COUNT = {"fn": "count"}


def title(kind, spec, locale="en", **result):
    spec = {"source": "work_items", "measures": [COUNT]} | spec
    result.setdefault("measures", [{"label": f"Label {index}"} for index in range(2)])
    return titles.of(SimpleNamespace(kind=kind, spec=spec), result, locale)


@pytest.mark.parametrize(
    ("kind", "spec", "expected"),
    [
        ("number", {}, "Tasks"),
        ("number", {"filters": OPEN}, "Open tasks"),
        ("number", {"filters": {"and": [OPEN, {"target_date__relative": "before_today"}]}}, "Late tasks"),
        ("bar", {"filters": OPEN, "group_by": {"key": "state__group", "bucket": None}}, "Open tasks by status"),
        ("line", {"group_by": {"key": "completed_at", "bucket": "week"}}, "Finished tasks each week"),
        ("line", {"group_by": {"key": "created_at", "bucket": "month"}}, "New tasks each month"),
        ("bar", {"source": "requests", "group_by": {"key": "department", "bucket": None}}, "Requests by department"),
        (
            "number",
            {"source": "requests", "measures": [{"fn": "median", "key": "time_to_resolve_hours"}]},
            "Median time to resolve",
        ),
        (
            "bar",
            {
                "source": "time_entries",
                "measures": [{"fn": "sum", "key": "logged_hours"}],
                "group_by": {"key": "user_id", "bucket": None},
            },
            "Logged time by person",
        ),
        (
            "progress",
            {"measures": [{"fn": "sum", "key": "completed_items"}, COUNT], "combine": "divide"},
            "Finished tasks divided by tasks",
        ),
        ("task_list", {"measures": None, "filters": OPEN}, "Open tasks"),
        ("calendar", {"date_key": "target_date"}, "Calendar by due date"),
        ("timeline", {"show": "projects"}, "Projects over the weeks"),
        ("workload", {}, "Workload by week"),
        ("workload", {"source": "time_entries"}, "Hours logged by week"),
    ],
)
def test_a_widget_without_a_title_gets_one_that_says_what_it_shows(kind, spec, expected):
    assert title(kind, spec) == expected


def test_names_of_custom_fields_come_only_from_the_result():
    key = "customproperty_00000000-0000-4000-8000-000000000001"
    spec = {"measures": [{"fn": "sum", "key": key}], "group_by": {"key": key, "bucket": None}}
    assert title("bar", spec, measures=[{"label": "Total of Price"}], group_label="Shop") == "Total of Price by Shop"
    # A reader who may not see the field does not learn its name.
    assert title("bar", spec, measures=[{"label": "?"}]) == "? by a field that no longer exists"


def test_arabic_has_no_small_letters():
    assert title("bar", {"filters": OPEN, "group_by": {"key": "priority", "bucket": None}}, "ar") == (
        "المهام المفتوحة حسب الأولوية"
    )
