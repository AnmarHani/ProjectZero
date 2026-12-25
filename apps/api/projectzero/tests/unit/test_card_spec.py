# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.core.errors import Invalid
from projectzero.ins import comparison, spec

pytestmark = [pytest.mark.unit, pytest.mark.feature("dashboards")]

COUNT = {"fn": "count"}
FIELD = "customproperty_4b1e0f52-6a43-4b0a-9a39-5d6c2e0a7f10"
DEFAULTS = {"combine": None, "group_by": None, "filters": {}, "sort": "value_desc", "target": None}
BY_STATE = {"key": "state__group", "bucket": None}
TO_RESOLVE = {"fn": "avg", "key": "time_to_resolve_hours"}

GOOD = {
    "task_list": {"source": "work_items", "limit": 10, "columns": ["ref", "name", "due"], "sort": "due", "filters": {}},
    "calendar": {"source": "requests", "date_key": "submitted_at", "filters": {}},
    "goal": {"source": "work_items", "measures": [COUNT], "target": 25},
    "number": {"source": "work_items", "measures": [COUNT], "filters": {"state_group__in": "started"}},
    "bar": {"source": "requests", "measures": [COUNT, TO_RESOLVE], "group_by": {"key": "department", "bucket": None}},
    "line": {
        "source": "work_items",
        "measures": [COUNT],
        "group_by": {"key": "created_at", "bucket": "week"},
        "sort": "label",
    },
    "pie": {"source": "work_items", "measures": [{"fn": "sum", "key": FIELD}], "group_by": BY_STATE},
    "table": {
        "source": "work_items",
        "measures": [{"fn": "sum", "key": FIELD}, {"fn": "max", "key": "age_days"}],
        "combine": "divide",
        "group_by": {"key": FIELD, "bucket": "month"},
        "sort": "label",
    },
    "progress": {"source": "work_items", "measures": [{"fn": "median", "key": FIELD}], "target": 50},
    "timeline": {"source": "work_items", "show": "tasks", "weeks": 8, "limit": 20, "filters": {}},
    "workload": {"source": "work_items", "measures": [COUNT], "weeks": 4, "per_day": 3, "filters": {}},
    "group": {"members": ["4b1e0f52-6a43-4b0a-9a39-5d6c2e0a7f10"]},
    "text": {"text": "Numbers of the IT department.\nUpdated on Mondays."},
}


@pytest.mark.parametrize("kind", spec.KINDS)
def test_one_good_spec_of_each_kind(kind):
    assert spec.check(kind, GOOD[kind]) == (
        GOOD[kind] if kind in ("text", "group", "task_list", "calendar", *spec.PLANNING) else DEFAULTS | GOOD[kind]
    )


def test_what_is_left_out_is_filled_in():
    assert spec.check("number", {"source": "work_items", "measures": [COUNT]}) == {
        "source": "work_items",
        "measures": [COUNT],
        **DEFAULTS,
    }
    assert spec.check("line", {**GOOD["line"], "sort": None})["sort"] == "label"
    assert spec.check("pie", {**GOOD["pie"], "group_by": {"key": "priority"}})["group_by"] == {
        "key": "priority",
        "bucket": None,
    }


def test_whether_a_custom_field_exists_or_holds_dates_is_not_asked_here():
    """It may be gone, or hidden from the person, and the card then says so when it is computed."""
    for bucket in (None, "day"):
        assert spec.check("bar", {**GOOD["bar"], "group_by": {"key": FIELD, "bucket": bucket}})


# (kind, what differs from the good spec of that kind, or the whole spec when it is not a dict) -> path and code
BAD = {
    "members required": ("group", {"members": None}, "spec.members", "required"),
    "member list required": ("group", {"members": "abc"}, "spec.members", "invalid"),
    "member id must be a string": ("group", {"members": [{}]}, "spec.members", "invalid"),
    "duplicate members": ("group", {"members": GOOD["group"]["members"] * 2}, "spec.members", "duplicate"),
    "no extra settings": ("group", {"text": "Title"}, "spec.text", "unknown_key"),
    "group on a number": ("number", {"group_by": BY_STATE}, "spec.group_by", "not_for_kind"),
    "group on a progress": ("progress", {"group_by": BY_STATE}, "spec.group_by", "not_for_kind"),
    "three measures": ("bar", {"measures": [COUNT] * 3}, "spec.measures", "measure_count"),
    "two measures on a pie": ("pie", {"measures": [COUNT] * 2}, "spec.measures", "measure_count"),
    "no measure": ("number", {"measures": []}, "spec.measures", "measure_count"),
    "combine with one measure": ("number", {"combine": "divide"}, "spec.combine", "combine_needs_two"),
    "bucket on a non-date key": (
        "bar",
        {"group_by": {"key": "department", "bucket": "week"}},
        "spec.group_by.bucket",
        "not_a_date",
    ),
    "date without a bucket": ("line", {"group_by": {"key": "created_at"}}, "spec.group_by.bucket", "bucket_required"),
    "text of 5001 characters": ("text", {"text": "x" * 5_001}, "spec.text", "max_length"),
    "unknown key": ("number", {"colour": "red"}, "spec.colour", "unknown_key"),
    "unknown key of a measure": ("number", {"measures": [{"fn": "count", "x": 1}]}, "spec.measures.0.x", "unknown_key"),
    "a key to count": ("number", {"measures": [{"fn": "count", "key": FIELD}]}, "spec.measures.0.key", "unknown_key"),
    "data on a text": ("text", {"source": "work_items"}, "spec.source", "unknown_key"),
    "bar without a group": ("bar", {"group_by": None}, "spec.group_by", "required"),
    "progress without a target": ("progress", {"target": None}, "spec.target", "progress_needs_target"),
    "progress with both": ("progress", {"measures": [COUNT] * 2}, "spec.target", "progress_needs_target"),
    "target on a number": ("number", {"target": 3}, "spec.target", "not_for_kind"),
    "unknown source": ("number", {"source": "projects"}, "spec.source", "invalid_choice"),
    "sum of nothing": ("number", {"measures": [{"fn": "sum"}]}, "spec.measures.0.key", "required"),
    "sum of a text": ("number", {"measures": [{"fn": "sum", "key": "name"}]}, "spec.measures.0.key", "unknown_field"),
    "key of another source": ("number", {"measures": [TO_RESOLVE]}, "spec.measures.0.key", "unknown_field"),
    "tree too long": ("number", {"filters": {"name__icontains": "x" * 20_000}}, "spec.filters", "max_length"),
    "tree not an object": ("number", {"filters": []}, "spec.filters", "invalid"),
    "unknown kind": ("chart", {}, "kind", "invalid_choice"),
    "no spec": ("number", None, "spec", "invalid"),
}


@pytest.mark.parametrize(("kind", "change", "path", "code"), BAD.values(), ids=BAD)
def test_one_bad_spec_for_each_rule(kind, change, path, code):
    body = None if change is None else GOOD.get(kind, GOOD["number"]) | change
    with pytest.raises(Invalid) as refused:
        spec.check(kind, body)
    assert (refused.value.code, refused.value.status) == ("invalid_card", 422)
    assert refused.value.details == {"path": path, "code": code}


@pytest.mark.parametrize(
    "kind,change",
    [
        ("goal", {"target": 0}),
        ("goal", {"target": None}),
        ("goal", {"measures": [COUNT, COUNT]}),
        ("calendar", {"date_key": "target_date"}),
        ("calendar", {"date_key": None}),
        ("task_list", {"limit": 51}),
        ("task_list", {"limit": False}),
        ("task_list", {"columns": ["name", "name"]}),
        ("task_list", {"columns": ["private"]}),
        ("task_list", {"sort": "unknown"}),
    ],
)
def test_more_kinds_validate_before_save(kind, change):
    with pytest.raises(Invalid):
        spec.check(kind, GOOD[kind] | change)


@pytest.mark.parametrize("kind,display", [("bar", "ranked"), ("pie", "pie"), ("pie", "battery")])
def test_chart_style_round_trip(kind, display):
    assert spec.check(kind, GOOD[kind] | {"display": display})["display"] == display


@pytest.mark.parametrize("kind,display", [("line", "ranked"), ("bar", "pie"), ("number", "battery")])
def test_incompatible_chart_style(kind, display):
    with pytest.raises(Invalid):
        spec.check(kind, GOOD[kind] | {"display": display})


def test_percentages_do_not_add_averages():
    with pytest.raises(Invalid):
        spec.check("pie", GOOD["pie"] | {"display": "battery", "measures": [{"fn": "avg", "key": FIELD}]})


@pytest.mark.feature("dashboards")
@pytest.mark.parametrize("days", [7, 30, 90])
def test_number_accepts_only_its_own_date_fields_for_comparison(days):
    for source, date_key in (("requests", "submitted_at"), ("work_items", "target_date")):
        compare = {"days": days, "date_key": date_key}
        assert spec.check("number", {"source": source, "measures": [COUNT], "compare": compare})["compare"] == compare
    with pytest.raises(Invalid):
        spec.check("line", GOOD["line"] | {"compare": {"date_key": "created_at", "days": days}})


@pytest.mark.feature("dashboards")
@pytest.mark.parametrize(
    "patch",
    [
        {"days": True},
        {"days": "7"},
        {"days": 28},
        {"days": None},
        {"date_key": FIELD},
        {"date_key": "submitted_at"},
        {"date_key": []},
        {"other": True},
    ],
)
def test_invalid_number_comparison(patch):
    with pytest.raises(Invalid):
        spec.check("number", GOOD["number"] | {"compare": {"date_key": "created_at", "days": 7, **patch}})


@pytest.mark.feature("dashboards")
def test_zero_and_missing_baselines_are_distinct_and_combined_values_are_compared_after_calculation():
    current = {"values": [1, "2.50"], "combined": "-0.50"}
    previous = {"values": [0, None], "combined": "-1"}
    assert comparison.changes(current, previous, False) == [
        {"absolute": "1", "relative": None},
        {"absolute": None, "relative": None},
    ]
    assert comparison.changes(current, previous, True) == [{"absolute": "0.50", "relative": "0.50000000"}]


@pytest.mark.feature("dashboards")
@pytest.mark.parametrize(
    "kind,changes",
    [
        ("task_list", {}),
        ("calendar", {"date_key": FIELD}),
        ("bar", {"group_by": {"key": FIELD}}),
        ("number", {"measures": [{"fn": "avg", "key": FIELD}]}),
        ("number", {"measures": [{"fn": "avg", "key": "approval_wait_hours"}]}),
    ],
)
def test_pending_approvals_exclude_task_lists_custom_fields_and_request_measures(kind, changes):
    with pytest.raises(Invalid):
        spec.check(kind, GOOD[kind] | {"source": "pending_approvals", **changes})
