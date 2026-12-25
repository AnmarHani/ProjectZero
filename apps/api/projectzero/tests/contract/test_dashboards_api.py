# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from types import SimpleNamespace

import pytest
from django.db import transaction

from projectzero.ins import spec
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.org import access, changes, teams
from projectzero.org.models import Team
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards")]

NUMBER = {"kind": "number", "title": "Late", "spec": {"source": "work_items", "measures": [{"fn": "count"}]}}
AT = {"x": 0, "y": 0, "w": 3, "h": 2}


@pytest.fixture
def org(workspace, make_user):
    """Sara shares Sales with Omar, who may change it, and with the team Networks, whose Lina and Adam may view it.
    Adam manages the organization's settings. Dana has nothing to do with it."""
    people = {
        name: make_user(f"{name.lower()}@example.com", display_name=name)
        for name in ("Sara", "Omar", "Lina", "Adam", "Dana")
    }
    with changes.change(workspace.owner) as ch:
        networks = teams.create(ch, name_en="Networks")
        for name in ("Lina", "Adam"):
            teams.add_member(ch, networks, people[name])
    give(people["Adam"], "admin", ORG)
    call = {name: caller(user) for name, user in people.items()}
    sales = call["Sara"]("POST", "dashboards/", {"name": {"en": "Sales", "ar": ""}, "starter": "work_items"}).json()
    omar = {"kind": "person", "id": str(people["Omar"].id)}
    sharing = {"view": [{"kind": "team", "id": str(networks.id)}], "edit": [omar]}
    assert call["Sara"]("PATCH", f"dashboards/{sales['id']}/", {"sharing": sharing}).status_code == 200
    return SimpleNamespace(networks=networks, call=call, sales=sales["id"], card=sales["cards"][0]["id"], **people)


def test_who_may_do_what(org):
    """The owner does everything, who may edit changes it and its widgets, who may view reads it, and for anybody
    else it does not exist."""
    one, cards = f"dashboards/{org.sales}/", f"dashboards/{org.sales}/cards/"
    # What Sara, Omar, Lina and Dana get.
    rights = [
        ("read", "GET", one, None, (200, 200, 200, 404)),
        ("rename", "PATCH", one, {"name": {"en": "Sales 2026"}}, (200, 200, 403, 404)),
        ("share", "PATCH", one, {"sharing": {"view": [], "edit": []}}, (200, 403, 403, 404)),
        ("delete", "DELETE", one, None, (204, 403, 403, 404)),
        ("add a widget", "POST", cards, NUMBER | {"layout": AT}, (201, 201, 403, 404)),
        ("change a widget", "PATCH", f"{cards}{org.card}/", {"title": "Open"}, (200, 200, 403, 404)),
        ("remove a widget", "DELETE", f"{cards}{org.card}/", None, (204, 204, 403, 404)),
    ]

    def status(person, method, address, body):
        with transaction.atomic():
            found = org.call[person](method, address, body).status_code
            transaction.set_rollback(True)
        return found

    people = ("Sara", "Omar", "Lina", "Dana")
    found = {name: tuple(status(person, *call) for person in people) for name, *call, _ in rights}
    assert found == {name: statuses for name, *_, statuses in rights}


def test_a_stranger_cannot_tell_a_dashboard_from_none(org):
    gone = uuid.uuid4()
    for method, end, body in (
        ("GET", "", None),
        ("PATCH", "", {"name": {"en": "x"}}),
        ("DELETE", "", None),
        ("POST", "cards/", NUMBER | {"layout": AT}),
        ("PATCH", f"cards/{org.card}/", {"title": "x"}),
        ("DELETE", f"cards/{org.card}/", None),
    ):
        there, nowhere = (org.call["Dana"](method, f"dashboards/{id}/{end}", body) for id in (org.sales, gone))
        assert (there.status_code, there.content) == (nowhere.status_code, nowhere.content)
        assert refusal(there) == (404, "not_found")


def test_a_viewer_does_not_learn_who_else_it_is_shared_with(org):
    as_lina, as_omar = (org.call[name]("GET", f"dashboards/{org.sales}/").json() for name in ("Lina", "Omar"))
    assert as_lina["sharing"] == {"view": [], "edit": []}
    assert (as_lina["is_shared"], as_lina["can_edit"], as_lina["is_mine"]) == (True, False, False)
    assert [row["sharing"] for row in org.call["Lina"]("GET", "dashboards/").json()["results"]] == [as_lina["sharing"]]
    assert as_omar["sharing"] == {
        "view": [{"kind": "team", "id": str(org.networks.id), "label": "Networks"}],
        "edit": [{"kind": "person", "id": str(org.Omar.id), "label": "Omar"}],
    }
    assert as_omar["can_edit"] and not as_omar["is_mine"]


def test_sharing_gives_no_access(org, workspace):
    project = Project.objects.create(name="Sales leads", identifier="LEAD", workspace=workspace, network=0)
    give(org.Sara, "editor", {"project": project.id})
    assert access.tier(org.Lina.id, project.id) == access.tier(org.Omar.id, project.id) == 0


def test_own_dashboards_come_first_then_the_shared_ones_by_name(org):
    for name in ("Zeta", "alpha"):
        assert org.call["Omar"]("POST", "dashboards/", {"name": {"en": name}}).status_code == 201
    rows = org.call["Omar"]("GET", "dashboards/").json()["results"]
    assert [(row["name"]["label"], row["is_mine"], row["card_count"]) for row in rows] == [
        ("alpha", True, 0),
        ("Zeta", True, 0),
        ("Sales", False, 3),
    ]
    assert not {"cards", "filters"} & set(rows[0])
    assert rows[2]["owner"] == {"id": str(org.Sara.id), "display_name": "Sara"}


def test_a_name_in_one_language_is_enough(org):
    made = org.call["Dana"]("POST", "dashboards/", {"name": {"en": "", "ar": "المبيعات"}})
    assert made.status_code == 201
    assert made.json()["name"] == {"en": "", "ar": "المبيعات", "label": "المبيعات"}
    refused = org.call["Dana"]("POST", "dashboards/", {"name": {"en": " ", "ar": ""}})
    assert refusal(refused) == (422, "invalid_dashboard")
    assert refused.json()["details"] == {"fields": {"name": "no_name"}}


@pytest.mark.feature("dashboards")
def test_a_starter_gives_three_valid_widgets_in_the_language_of_who_creates_it(org, make_user):
    huda = make_user("huda@example.com", language="ar")
    for starter, titles in {
        "work_items": ["المهام المفتوحة", "المهام حسب الحالة", "المهام الجديدة كل أسبوع"],
        "requests": ["الطلبات المفتوحة", "متوسط مدة الحل", "الطلبات حسب القسم"],
    }.items():
        made = caller(huda)("POST", "dashboards/", {"name": {"ar": "لوحتي"}, "starter": starter})
        assert made.status_code == 201
        cards = made.json()["cards"]
        assert [card["title"] for card in cards] == titles
        assert all(spec.check(card["kind"], card["spec"]) == card["spec"] for card in cards)
    empty = org.call["Dana"]("POST", "dashboards/", {"name": {"en": "Empty"}, "starter": None}).json()
    assert (empty["cards"], empty["filters"], empty["version"]) == ([], {}, 1)


@pytest.mark.feature("dashboards")
def test_the_grid_moves_many_widgets_at_once_and_only_its_own(org):
    sara, address = org.call["Sara"], f"dashboards/{org.sales}/"
    first, second = sara("GET", address).json()["cards"][:2]
    other = sara("POST", "dashboards/", {"name": {"en": "Other"}, "starter": "requests"}).json()["cards"][0]
    before = sara("GET", address).json()["version"]

    moved = [
        {"card": first["id"], "x": 6, "y": 8, "w": 6, "h": 3},
        {"card": second["id"], "x": 0, "y": 8, "w": 6, "h": 12},
    ]
    answer = sara("PATCH", address, {"layout": moved, "version": before})
    assert answer.status_code == 200
    layouts = {card["id"]: card["layout"] for card in answer.json()["cards"]}
    assert layouts[first["id"]] == {"x": 6, "y": 8, "w": 6, "h": 3}
    assert layouts[second["id"]] == {"x": 0, "y": 8, "w": 6, "h": 12}
    assert answer.json()["version"] == before + 1

    stale = sara("PATCH", address, {"layout": moved, "version": before})
    assert refusal(stale) == (409, "changed_elsewhere")
    foreign = sara("PATCH", address, {"layout": [{"card": other["id"], **AT}]})
    assert refusal(foreign) == (422, "invalid_dashboard")
    assert foreign.json()["details"] == {"fields": {"layout": "unknown_card"}}
    for wrong, code in (({"x": 7, "w": 6}, "too_wide"), ({"h": 13}, "max_value"), ({"y": -1}, "min_value")):
        refused = sara("PATCH", address, {"layout": [{"card": first["id"], **AT, **wrong}]})
        assert refused.json()["details"] == {"fields": {"layout": code}}


def test_a_widget_is_checked_and_its_version_grows_when_what_it_shows_changes(org):
    sara, cards = org.call["Sara"], f"dashboards/{org.sales}/cards/"
    wrong = sara("POST", cards, NUMBER | {"spec": NUMBER["spec"] | {"group_by": {"key": "priority"}}, "layout": AT})
    assert refusal(wrong) == (422, "invalid_card")
    assert wrong.json()["details"] == {"path": "spec.group_by", "code": "not_for_kind"}
    assert sara("POST", cards, NUMBER | {"layout": AT | {"w": 13}}).json()["details"] == {
        "path": "layout.w",
        "code": "max_value",
    }

    made = sara("POST", cards, NUMBER | {"layout": AT}).json()
    assert {key: made[key] for key in ("kind", "title", "layout", "version")} == {
        "kind": "number",
        "title": "Late",
        "layout": AT,
        "version": 1,
    }
    assert made["spec"] == spec.check("number", NUMBER["spec"])
    renamed = sara("PATCH", f"{cards}{made['id']}/", {"title": "Late items", "layout": AT | {"y": 4}}).json()
    assert (renamed["title"], renamed["layout"]["y"], renamed["version"]) == ("Late items", 4, 1)
    half = sara("PATCH", f"{cards}{made['id']}/", {"layout": {"y": 4}})
    assert half.json()["details"] == {"path": "layout.x", "code": "required"}
    bar = {"kind": "bar", "spec": NUMBER["spec"] | {"group_by": {"key": "priority"}}}
    assert sara("PATCH", f"{cards}{made['id']}/", bar).json()["version"] == 2
    back = sara("PATCH", f"{cards}{made['id']}/", {"kind": "number"})
    assert back.json()["details"] == {"path": "spec.group_by", "code": "not_for_kind"}


def test_a_dashboard_holds_at_most_30_widgets(org):
    dashboard = Dashboard.objects.get(id=org.sales)
    Card.objects.bulk_create(
        Card(dashboard=dashboard, kind="text", spec={"text": str(n)}, layout=AT) for n in range(30 - 3)
    )
    refused = org.call["Omar"]("POST", f"dashboards/{org.sales}/cards/", NUMBER | {"layout": AT})
    assert refusal(refused) == (409, "too_many_cards")
    assert dashboard.cards.count() == 30


def test_a_widget_of_another_dashboard_is_not_found_here(org):
    other = org.call["Omar"]("POST", "dashboards/", {"name": {"en": "Mine"}}).json()
    assert org.call["Omar"]("PATCH", f"dashboards/{other['id']}/cards/{org.card}/", {"title": "x"}).status_code == 404


def test_when_the_owner_has_left_who_manages_the_settings_may_take_it_over_or_delete_it(org):
    address = f"dashboards/{org.sales}/"
    assert refusal(org.call["Adam"]("PATCH", address, {"owner": "me"})) == (403, "owner_only")
    org.Sara.is_active = False
    org.Sara.save()
    assert org.call["Lina"]("GET", address).json()["owner_gone"] is True
    for method, body in (("PATCH", {"owner": "me"}), ("DELETE", None)):
        assert refusal(org.call["Omar"](method, address, body)) == (403, "owner_only")
    with transaction.atomic():
        assert org.call["Adam"]("DELETE", address).status_code == 204
        transaction.set_rollback(True)
    taken = org.call["Adam"]("PATCH", address, {"owner": "me"}).json()
    assert (taken["owner"]["id"], taken["is_mine"], taken["owner_gone"], taken["can_edit"]) == (
        str(org.Adam.id),
        True,
        False,
        True,
    )
    assert taken["sharing"]["edit"] == [{"kind": "person", "id": str(org.Omar.id), "label": "Omar"}]


def test_a_team_that_a_dashboard_is_shared_with_is_in_use(org):
    address = f"teams/{org.networks.id}/"
    use = {"kind": "dashboard", "place": {"organization": True}, "label": "The whole organization"}
    assert org.call["Adam"]("GET", f"{address}usage/").json()["uses"] == [use | {"role": "Can view dashboards"}]
    assert refusal(org.call["Adam"]("DELETE", address)) == (409, "team_in_use")
    assert Team.objects.filter(id=org.networks.id).exists()


def test_filters_of_a_dashboard_are_kept_within_their_size(org):
    address = f"dashboards/{org.sales}/"
    tree = {"and": [{"priority__in": "urgent,high"}]}
    assert org.call["Omar"]("PATCH", address, {"filters": tree}).json()["filters"] == tree
    too_long = org.call["Omar"]("PATCH", address, {"filters": {"name__icontains": "x" * 20_000}})
    assert too_long.json()["details"] == {"fields": {"filters": "max_length"}}


@pytest.mark.feature("dashboards")
def test_groups_keep_widget_layouts_and_release_members_when_removed(org):
    owner, editor, viewer = (org.call[name] for name in ("Sara", "Omar", "Lina"))
    address = f"dashboards/{org.sales}/"
    cards = f"{address}cards/"
    text = editor("POST", cards, {"kind": "text", "spec": {"text": "Summary"}, "layout": AT}).json()
    first = {"kind": "group", "title": " Overview ", "spec": {"members": [text["id"], org.card]}, "layout": AT}
    assert refusal(viewer("POST", cards, first)) == (403, "view_only")
    made = editor("POST", cards, first)
    assert made.status_code == 201
    group = made.json()
    assert group["title"] == "Overview"
    assert group["spec"] == first["spec"]
    url = f"{cards}{group['id']}/"
    assert refusal(viewer("PATCH", url, {"title": "A"})) == (403, "view_only")
    assert refusal(viewer("DELETE", url)) == (403, "view_only")
    assert viewer("POST", f"{url}data/", {}).json()["error"]["code"] == "bad_spec"
    assert viewer("POST", f"{url}items/", {}).json()["error"]["code"] == "bad_spec"
    assert refusal(viewer("GET", f"{url}data.csv")) == (409, "bad_spec")
    renamed = editor("PATCH", url, {"title": "Forecast"}).json()
    assert (renamed["title"], renamed["spec"], renamed["version"]) == ("Forecast", group["spec"], 1)
    before = viewer("GET", address).json()
    assert renamed in before["cards"]
    assert owner("DELETE", f"{cards}{org.card}/").status_code == 204
    after = viewer("GET", address).json()
    assert after["version"] == before["version"] + 1
    assert renamed | {"spec": {"members": [text["id"]]}, "version": 2} in after["cards"]
    assert editor("DELETE", url).status_code == 204
    assert text in viewer("GET", address).json()["cards"]
    assert editor("POST", cards, first | {"spec": {"members": [text["id"]]}}).status_code == 201


@pytest.mark.feature("dashboards")
def test_only_available_widgets_of_this_dashboard_can_join_a_group(org):
    call, cards = org.call["Omar"], f"dashboards/{org.sales}/cards/"
    other = org.call["Sara"]("POST", "dashboards/", {"name": {"en": "Private"}, "starter": "requests"}).json()
    foreign = other["cards"][0]["id"]
    empty = {"kind": "group", "title": "Details", "spec": {"members": []}, "layout": AT}
    first = call("POST", cards, empty | {"spec": {"members": [org.card]}}).json()["id"]
    second = call("POST", cards, empty).json()["id"]
    one, two = f"{cards}{first}/", f"{cards}{second}/"
    for bad in ([org.card], [first], [second], [foreign], [str(uuid.uuid4())], ["bad"]):
        spec_change = {"spec": {"members": bad}}
        for answer in (call("POST", cards, empty | spec_change), call("PATCH", two, spec_change)):
            assert refusal(answer) == (422, "invalid_card")
            assert answer.json()["details"] == {"path": "spec.members", "code": "invalid"}
    assert refusal(call("POST", cards, empty | {"spec": {}})) == (422, "invalid_card")
    assert refusal(call("PATCH", one, {"title": "  "})) == (422, "invalid_card")
    assert refusal(call("POST", cards, empty | {"title": ""})) == (422, "invalid_card")
    assert refusal(call("PATCH", one, NUMBER)) == (422, "invalid_card")
    assert refusal(call("PATCH", f"{cards}{org.card}/", empty)) == (422, "invalid_card")
    assert refusal(call("PATCH", one, {"spec": {"members": [org.card] * 2}})) == (422, "invalid_card")
    assert call("PATCH", one, {"spec": {"members": [org.card]}}).json()["version"] == 1
    assert call("PATCH", one, {"spec": {"members": []}}).json()["version"] == 2
    assert call("PATCH", two, {"spec": {"members": [org.card]}}).json()["version"] == 2
