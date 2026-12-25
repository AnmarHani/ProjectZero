# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from projectzero.items.sticky_pin_models import StickyPin
from plane.app.serializers import StickySerializer
from plane.db.models import Sticky, WorkspaceMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("stickies")]

W = "/api/workspaces/northwind/stickies/"
PLACE = {"x": 0.25, "y": 1.0, "width": 300, "height": 200, "order": 3, "folded": False}


@pytest.fixture
def person(make_user, workspace):
    def make(**kw):
        user = make_user(f"{uuid.uuid4().hex}@example.com", **kw)
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=15)
        client = Client()
        client.force_login(user)

        def call(method, address="", data=None):
            return getattr(client, method)(W + address, json.dumps(data or {}), content_type="application/json")

        def write(text, pin=None):
            sticky = call("post", data={"description_html": f"<p>{text}</p>"}).json()
            return change(sticky, pin=pin).json() if pin else sticky

        def change(sticky, **values):
            return call("patch", f"{sticky['id']}/", values)

        def texts(query=""):
            return [row["description_stripped"] for row in client.get(W + query).json()["results"]]

        call.write, call.change, call.texts, call.user = write, change, texts, user
        call.get = lambda query="": client.get(W + query).json()
        return call

    return make


@pytest.fixture
def sara(person):
    return person()


def test_a_sticky_floats_moves_and_goes_back_to_its_old_place(sara):
    first, second, third = (sara.write(text) for text in ("one", "two", "three"))
    assert first["pin"] is None
    assert sara.change(second, pin=PLACE).json()["pin"] == PLACE
    assert sara.texts("?pinned=false") == ["three", "one"]
    assert [row["pin"] for row in sara.get("?pinned=true")["results"]] == [PLACE]

    # What is not named stays as it is.
    moved = sara.change(second, pin={"x": 0, "folded": True}).json()
    assert moved["pin"] == PLACE | {"x": 0.0, "folded": True}
    assert sara.change(second, description_html="<p>2</p>").json()["pin"] == moved["pin"]

    assert sara.change(second, pin=None).json()["pin"] is None
    assert sara.texts("?pinned=false") == sara.texts() == ["three", "2", "one"]
    assert sara.change(third, pin=None).status_code == 200


def test_where_it_floats_is_not_a_change_of_the_sticky(sara):
    before = sara.write("one")
    after = sara.change(before, pin=PLACE).json()
    assert after == before | {"pin": PLACE}


def test_a_new_sticky_can_float_at_once(sara):
    made = sara("post", data={"description_html": "<p>one</p>", "pin": {}})
    assert made.status_code == 201
    assert made.json()["pin"] == {"x": 1.0, "y": 0.0, "width": 280, "height": 240, "order": 0, "folded": False}


@pytest.mark.parametrize(
    "wrong",
    [{"x": -0.1}, {"y": 1.1}, {"x": "left"}, {"width": 179}, {"height": 119}, {"width": 5001}, {"order": -1}, "top"],
)
def test_a_place_outside_the_window_is_refused(sara, wrong):
    sticky = sara.write("one", pin=PLACE)
    assert sara.change(sticky, description_html="<p>two</p>", pin=wrong).status_code == 400
    assert sara.get()["results"] == [sticky]


def test_nobody_else_learns_of_it_or_moves_it(sara, person):
    sticky, omar = sara.write("one", pin=PLACE), person()
    assert all(omar.texts(query) == [] for query in ("", "?pinned=true", "?pinned=false", "?query=one"))
    for method, data in (("patch", {"pin": PLACE | {"x": 0}}), ("patch", {"pin": None}), ("delete", None)):
        closed, missing = (omar(method, f"{pk}/", data) for pk in (sticky["id"], uuid.uuid4()))
        assert closed.status_code == missing.status_code == 403
        assert closed.content == missing.content
    assert StickyPin.objects.get().x == PLACE["x"]


def test_at_most_ten_float_at_once(sara, person):
    floating = [sara.write(f"{number}", pin=PLACE) for number in range(10)]
    one_more = sara.write("one more")
    refused = sara.change(one_more, description_html="<p>changed</p>", pin=PLACE)
    assert refused.status_code == 400
    assert refused.json()["error"] == "At most 10 stickies can float at once. Unpin one of them first."
    assert Sticky.objects.get(pk=one_more["id"]).description_html == "<p>one more</p>"

    # One of the ten may still move, another person has ten of their own, and a deleted one leaves room.
    assert sara.change(floating[0], pin={"x": 0}).status_code == 200
    assert person().write("mine", pin=PLACE)["pin"] == PLACE
    assert sara("delete", f"{floating[0]['id']}/").status_code == 204
    assert sara.change(one_more, pin=PLACE).status_code == 200


def test_the_refusal_is_in_the_language_of_the_person(person):
    sara = person(language="ar")
    stickies = [sara.write(f"{number}", pin=PLACE) for number in range(11)]
    assert "10 ملاحظات لاصقة" in stickies[-1]["error"]


def test_the_search_finds_floating_ones_too(sara):
    sara.write("call the printer", pin=PLACE)
    sara.write("call the hotel")
    sara.write("buy chairs")
    found = {row["description_stripped"]: row["pin"] for row in sara.get("?query=call")["results"]}
    assert found == {"call the printer": PLACE, "call the hotel": None}
    assert sara.texts("?query=call&pinned=false") == ["call the hotel"]


def test_pages_without_floating_ones_miss_nothing(sara):
    stickies = [sara.write(f"{number}") for number in range(7)]
    for sticky in stickies[1::2]:
        sara.change(sticky, pin=PLACE)
    pages = [sara.get(f"?pinned=false&per_page=2&cursor=2:{page}:0") for page in (0, 1)]
    assert [row["description_stripped"] for page in pages for row in page["results"]] == ["6", "4", "2", "0"]
    assert [page["next_page_results"] for page in pages] == [True, False]
    assert pages[0]["total_count"] == 4


def test_a_list_asks_for_the_places_once(sara, django_assert_num_queries):
    sara.write("one", pin=PLACE)
    sara.get()  # the first call of a person asks for more
    with CaptureQueriesContext(connection) as one:
        sara.get()
    queries = len(one)
    for number in range(3):
        sara.write(f"{number}")
        sara.write(f"{number}", pin=PLACE)
    with django_assert_num_queries(queries):
        assert sum(bool(row["pin"]) for row in sara.get()["results"]) == 4


def test_it_goes_when_the_sticky_is_deleted_for_good(sara):
    sticky = sara.write("one", pin=PLACE)
    assert sara("delete", f"{sticky['id']}/").status_code == 204
    assert sara.texts("?pinned=true") == []
    Sticky.all_objects.filter(pk=sticky["id"]).delete()  # as Plane's nightly purge does
    assert not StickyPin.objects.exists()


def test_a_text_and_a_colour_saved_at_the_same_moment_both_stay(sara):
    """Each of the two requests read the sticky before the other one wrote it."""
    sticky = Sticky.objects.get(pk=sara.write("one")["id"])
    colour = StickySerializer(sticky, data={"background_color": "pink"}, partial=True)
    place = StickySerializer(Sticky.objects.get(pk=sticky.pk), data={"pin": PLACE}, partial=True)
    sara.change({"id": sticky.pk}, description_html="<p>written meanwhile</p>")
    for late in (colour, place):
        assert late.is_valid()
        late.save()
    sticky.refresh_from_db()
    assert (sticky.description_stripped, sticky.background_color) == ("written meanwhile", "pink")
