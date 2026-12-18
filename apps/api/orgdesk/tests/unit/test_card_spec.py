# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from orgdesk.core.errors import Invalid
from orgdesk.ins import spec

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-20.2")]

COUNT = {"fn": "count"}
FIELD = "customproperty_4b1e0f52-6a43-4b0a-9a39-5d6c2e0a7f10"
DEFAULTS = {"combine": None, "group_by": None, "filters": {}, "sort": "value_desc", "target": None}
BY_STATE = {"key": "state__group", "bucket": None}
TO_RESOLVE = {"fn": "avg", "key": "time_to_resolve_hours"}

GOOD = {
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
    "text": {"text": "Numbers of the IT department.\nUpdated on Mondays."},
}


@pytest.mark.parametrize("kind", spec.KINDS)
def test_one_good_spec_of_each_kind(kind):
    assert spec.check(kind, GOOD[kind]) == (GOOD[kind] if kind == "text" else DEFAULTS | GOOD[kind])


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
