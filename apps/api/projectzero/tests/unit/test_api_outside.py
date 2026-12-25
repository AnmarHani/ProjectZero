# SPDX-License-Identifier: AGPL-3.0-only

"""One form for lists and one for refusals, whatever the view inside answers."""

import pytest
from django.http import QueryDict
from rest_framework.exceptions import ErrorDetail

from projectzero.core.errors import Invalid
from projectzero.org.tokens.outside import Asked, asked, refused, shown

pytestmark = [pytest.mark.unit, pytest.mark.feature("access")]


def test_the_view_inside_is_asked_in_its_own_words():
    query = QueryDict("limit=20&cursor=20:1:0&group_by=state_id&order_by=name", mutable=True)
    assert asked(query) == Asked(20, None)
    assert query.dict() == {"per_page": "20", "cursor": "20:1:0", "order_by": "name"}

    query = QueryDict("cursor=o50", mutable=True)
    assert asked(query) == Asked(50, 50)
    assert query.dict() == {}

    query = QueryDict("group_by=PRIORITY", mutable=True)
    asked(query, "/api/workspaces/northwind/advance-analytics-charts/")
    assert query["group_by"] == "PRIORITY"

    versions = "/api/workspaces/northwind/projects/1/work-items/2/description-versions/"
    query = QueryDict("limit=20", mutable=True)
    asked(query, versions)
    assert query["cursor"] == "20:0:0"
    with pytest.raises(Invalid):
        asked(QueryDict("cursor=x", mutable=True), versions)


LONG = "9" * 5000


@pytest.mark.parametrize(
    "text",
    [
        *("limit=0", "limit=101", "limit=-1", "limit=x", "limit=1.5", f"limit={LONG}"),
        *("cursor=o", "cursor=ox", f"cursor=o{LONG}", "cursor=p2", "cursor=p2:0", "cursor=p2:101", f"cursor=p{LONG}:5"),
        *("cursor=0:1:0", "cursor=1000:1:0", f"cursor=20:{LONG}:0", f"cursor={LONG}", f"cursor=x{LONG}"),
    ],
    ids=lambda text: text[:16],
)
def test_a_wrong_question_is_refused(text):
    with pytest.raises(Invalid):
        asked(QueryDict(text, mutable=True))


def test_the_size_of_a_page_belongs_to_the_cursor():
    query = QueryDict("limit=100&cursor=20:1:0", mutable=True)
    assert asked(query) == Asked(20, None) and query["per_page"] == "20"
    cursor = shown({"results": [1], "next_page": 2, "total": 3}, Asked(20, None))["next_cursor"]
    query = QueryDict(f"limit=100&cursor={cursor}", mutable=True)
    assert asked(query) == Asked(20, None)
    assert query.dict() == {"per_page": "20", "page": "2"}


def test_the_answer_to_a_change_is_whole():
    """Its next page would be the change once more."""
    whole = {"results": [1, 2, 3], "next_cursor": None, "total_count": 3}
    for data in ([1, 2, 3], {"results": [1, 2, 3]}):
        assert shown(data, Asked(2, None), pages=False) == whole


def test_a_whole_list_is_cut_into_pages():
    rows, found, cursor = list(range(7)), [], ""
    while cursor is not None:
        query = QueryDict(f"limit=3&cursor={cursor}", mutable=True)
        page = shown(rows, asked(query))
        assert page["total_count"] == 7
        found.append(page["results"])
        cursor = page["next_cursor"]
    assert found == [[0, 1, 2], [3, 4, 5], [6]]


def test_the_page_of_a_view_keeps_its_cursor():
    page = {
        "grouped_by": None,
        "sub_grouped_by": None,
        "total_count": 51,
        "next_cursor": "50:1:0",
        "prev_cursor": "50:-1:1",
        "next_page_results": True,
        "prev_page_results": False,
        "count": 50,
        "total_pages": 2,
        "total_results": 51,
        "extra_stats": None,
        "results": [{"id": 1}],
    }
    question = Asked(50, None)
    assert shown(page, question) == {"results": [{"id": 1}], "next_cursor": "50:1:0", "total_count": 51}
    assert shown({**page, "next_page_results": False}, question)["next_cursor"] is None
    ours = shown({"results": [1], "next_cursor": None, "more": 2}, question)
    assert ours == {"results": [1], "next_cursor": None, "total_count": None, "more": 2}


def test_what_is_no_list_stays_as_it_is():
    question = Asked(50, None)
    for data in ({"id": 1, "name": "Banner"}, {"results": {"issue": []}}, None, "text"):
        assert shown(data, question) == data


def test_a_refusal_of_a_view_gets_the_one_form():
    ours = {"code": "x", "message": "y", "details": {}}
    assert refused(409, ours, "en") == ours
    assert refused(400, {"error": "Issue IDs are required"}, "en") == {
        "code": "invalid",
        "message": "Work item IDs are required",
        "details": {},
    }
    assert refused(400, {"name": ["This field is required."]}, "en") == {
        "code": "invalid",
        "message": "name: This field is required.",
        "details": {"fields": {"name": ["invalid"]}},
    }
    nested = {"members": [{}, {"role": [ErrorDetail("Not a role.", "does_not_exist")]}], "name": {"en": ["Too long."]}}
    assert refused(400, nested, "en") == {
        "code": "invalid",
        "message": "members.1.role: Not a role. name.en: Too long.",
        "details": {"fields": {"members.1.role": ["does_not_exist"], "name.en": ["invalid"]}},
    }
    several = refused(400, [{"id": [ErrorDetail("Not an ID.", "invalid")]}], "en")
    assert (several["message"], several["details"]) == ("0.id: Not an ID.", {"fields": {"0.id": ["invalid"]}})
    assert refused(400, ["Too many."], "en")["message"] == "Too many."
    assert refused(500, {"error": "secret"}, "en")["code"] == "server_error"
    assert "secret" not in str(refused(500, {"error": "secret"}, "en"))
    assert refused(403, None, "ar")["code"] == "forbidden"
    shouted = refused(400, {"error_code": 4091, "error_message": "INVALID_ARCHIVE_STATE_GROUP"}, "en")
    assert shouted["code"] == "only_finished_go_to_the_archive" and shouted["message"].startswith("Only completed")
