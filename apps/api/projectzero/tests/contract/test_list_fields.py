# SPDX-License-Identifier: AGPL-3.0-only

"""Plane's lists of work items are sorted and grouped by fields, and a field the reader may not see cannot be
used for either."""

import uuid
from datetime import date
from types import SimpleNamespace

import pytest
from django.test import Client

from projectzero.items import values
from projectzero.items.field_models import Field, FieldOption, FieldRole
from projectzero.org import roles
from projectzero.tests.give import give
from plane.db.models import Cycle, CycleIssue, Issue, Module, ModuleIssue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("custom_fields")]

W = "/api/workspaces/northwind/"


@pytest.fixture
def web(workspace, make_user):
    """The project Website with four items, made in the order Alpha, Bravo, Charlie, Delta. Huda manages the project
    and Sara works in it."""
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    people = {name: make_user(f"{name}@web.example.com", display_name=name) for name in ("huda", "sara")}
    give(people["huda"], "manager", {"project": project.id})
    give(people["sara"], "editor", {"project": project.id})
    items = {name: Issue.objects.create(name=name, project=project) for name in ("Alpha", "Bravo", "Charlie", "Delta")}
    return SimpleNamespace(project=project, items=items, **people)


def field(web, type, view=None, options=()):
    made = Field.objects.create(scope_type="project", project=web.project, type=type, name_en=type.title())
    if view:
        FieldRole.objects.create(field=made, role=roles.builtin(view), can_view=True)
    made.choices = {
        name: FieldOption.objects.create(field=made, name_en=name, position=position)
        for position, name in enumerate(options)
    }
    return made


def fill(web, made, answers):
    """`answers` is `{item name: raw value}`, as a form sends it."""
    question = {
        "field_id": str(made.id),
        "type": made.type,
        "required": False,
        "options": [{"id": str(option.id)} for option in made.choices.values()],
    }
    for name, raw in answers.items():
        values.set(web.items[name].id, {str(made.id): raw}, [question], check_required=False)


def key(made):
    return f"customproperty_{made.id}"


def get(user, address):
    signed_in = Client(raise_request_exception=False)
    signed_in.force_login(user)
    return signed_in.get(address)


def listed(user, web, query, address=None):
    response = get(user, address or f"{W}projects/{web.project.id}/issues/?{query}")
    assert response.status_code == 200, response.content
    return response.json()["results"]


def names(rows):
    return [row["name"] for row in rows]


def groups(results):
    """`{group: [item names]}` of a grouped list, without the empty groups."""
    return {group: sorted(names(found["results"])) for group, found in results.items() if found["results"]}


NEWEST_FIRST = ["Delta", "Charlie", "Bravo", "Alpha"]


class TestSorting:
    @pytest.mark.parametrize(
        ("kind", "low", "high"),
        [
            ("number", "9", "10"),
            ("money", "9.99", "10.01"),
            ("progress", 9, 10),
            ("rating", 2, 3),
            ("date", "2026-12-31", "2027-01-01"),
            ("datetime", "2027-01-01T01:00:00+03:00", "2026-12-31T23:00:00Z"),
            ("long_text", "alpha", "Bravo"),
            ("link", "https://example.org/a", "https://example.org/B"),
        ],
    )
    def test_typed_values_both_ways_with_ties_newest_first_and_empty_last(self, web, kind, low, high):
        made = field(web, kind)
        fill(web, made, {"Alpha": high, "Bravo": low, "Charlie": high})
        assert names(listed(web.sara, web, f"order_by={key(made)}")) == ["Bravo", "Charlie", "Alpha", "Delta"]
        assert names(listed(web.sara, web, f"order_by=-{key(made)}")) == ["Charlie", "Alpha", "Bravo", "Delta"]

    def test_an_option_by_its_place_in_the_list_and_not_by_its_name(self, web):
        size = field(web, "dropdown", options=("Small", "Large", "Medium"))
        fill(
            web,
            size,
            {
                name: str(size.choices[choice].id)
                for name, choice in [("Alpha", "Medium"), ("Bravo", "Small"), ("Charlie", "Large")]
            },
        )
        assert names(listed(web.sara, web, f"order_by={key(size)}")) == ["Bravo", "Charlie", "Alpha", "Delta"]
        assert names(listed(web.sara, web, f"order_by=-{key(size)}")) == ["Alpha", "Charlie", "Bravo", "Delta"]

    def test_several_options_by_the_first_of_them(self, web):
        tags = field(web, "labels", options=("Red", "Green", "Blue"))
        ids = {name: str(option.id) for name, option in tags.choices.items()}
        fill(web, tags, {"Alpha": [ids["Blue"]], "Bravo": [ids["Green"], ids["Blue"]], "Charlie": [ids["Red"]]})
        assert names(listed(web.sara, web, f"order_by={key(tags)}")) == ["Charlie", "Bravo", "Alpha", "Delta"]
        assert names(listed(web.sara, web, f"order_by=-{key(tags)}")) == ["Alpha", "Bravo", "Charlie", "Delta"]

    def test_text_without_regard_to_case(self, web):
        code = field(web, "text")
        fill(web, code, {"Alpha": "beta", "Bravo": "Alpha", "Charlie": "gamma"})
        assert names(listed(web.sara, web, f"order_by={key(code)}")) == ["Bravo", "Alpha", "Charlie", "Delta"]
        assert names(listed(web.sara, web, f"order_by=-{key(code)}")) == ["Charlie", "Alpha", "Bravo", "Delta"]

    def test_a_person_by_name(self, web):
        owner = field(web, "person")
        fill(web, owner, {"Alpha": str(web.sara.id), "Bravo": str(web.huda.id)})
        assert names(listed(web.sara, web, f"order_by={key(owner)}")) == ["Bravo", "Alpha", "Delta", "Charlie"]
        assert names(listed(web.sara, web, f"order_by=-{key(owner)}")) == ["Alpha", "Bravo", "Delta", "Charlie"]

    def test_a_box_that_is_not_ticked_as_unticked(self, web):
        done = field(web, "checkbox")
        fill(web, done, {"Alpha": True, "Charlie": False})
        assert names(listed(web.sara, web, f"order_by={key(done)}")) == ["Delta", "Charlie", "Bravo", "Alpha"]
        assert names(listed(web.sara, web, f"order_by=-{key(done)}")) == ["Alpha", "Delta", "Charlie", "Bravo"]

    def test_a_field_hidden_from_the_reader_sorts_like_an_unknown_key(self, web):
        salary = field(web, "number", view="manager")
        fill(web, salary, {"Alpha": "1", "Bravo": "4", "Charlie": "2", "Delta": "3"})
        assert names(listed(web.huda, web, f"order_by=-{key(salary)}")) == ["Bravo", "Delta", "Charlie", "Alpha"]
        unknown = names(listed(web.sara, web, f"order_by=-customproperty_{uuid.uuid4()}"))
        assert names(listed(web.sara, web, f"order_by=-{key(salary)}")) == unknown == NEWEST_FIRST

    def test_files_and_related_items_are_not_sorted_by(self, web):
        link = field(web, "relation")
        fill(web, link, {"Delta": str(web.items["Alpha"].id)})
        assert names(listed(web.sara, web, f"order_by={key(link)}")) == NEWEST_FIRST


class TestGrouping:
    def test_by_an_option_with_every_option_as_a_group(self, web):
        size = field(web, "dropdown", options=("Small", "Large"))
        small, large = (str(size.choices[name].id) for name in ("Small", "Large"))
        fill(web, size, {"Alpha": small, "Bravo": large, "Charlie": small})
        results = listed(web.sara, web, f"group_by={key(size)}")
        assert list(results) == [small, large, "None"]
        assert groups(results) == {small: ["Alpha", "Charlie"], large: ["Bravo"], "None": ["Delta"]}
        assert {group: found["total_results"] for group, found in results.items()} == {small: 2, large: 1, "None": 1}

    def test_load_more_with_the_cursor_of_a_grouped_list(self, web):
        size, cost = field(web, "dropdown", options=("Small", "Large")), field(web, "money")
        small, large = (str(size.choices[name].id) for name in ("Small", "Large"))
        fill(web, size, {"Alpha": small, "Bravo": small, "Charlie": small})
        fill(web, cost, {"Alpha": "10", "Bravo": "9", "Charlie": "9"})
        path = f"{W}projects/{web.project.id}/issues/?per_page=2&order_by={key(cost)}"
        first = get(web.sara, f"{path}&group_by={key(size)}").json()
        assert first["results"][large] == {"results": [], "total_results": 0}
        assert first["results"][small]["total_results"] == 3
        assert names(first["results"][small]["results"]) == ["Charlie", "Bravo"]
        assert first["next_page_results"]
        more = get(web.sara, f"{path}&field_group={key(size)}:{small}&cursor={first['next_cursor']}").json()
        assert names(more["results"]) == ["Alpha"]
        assert more["total_count"] == 3
        assert not more["next_page_results"]

    def test_an_item_with_two_options_is_in_both_groups(self, web):
        tags = field(web, "labels", options=("Red", "Blue"))
        red, blue = (str(tags.choices[name].id) for name in ("Red", "Blue"))
        fill(web, tags, {"Alpha": [red, blue], "Bravo": [blue]})
        results = listed(web.sara, web, f"group_by={key(tags)}")
        assert groups(results) == {red: ["Alpha"], blue: ["Alpha", "Bravo"], "None": ["Charlie", "Delta"]}

    def test_a_box_in_two_groups(self, web):
        done = field(web, "checkbox")
        fill(web, done, {"Alpha": True, "Bravo": False})
        results = listed(web.sara, web, f"group_by={key(done)}")
        assert groups(results) == {"True": ["Alpha"], "False": ["Bravo", "Charlie", "Delta"]}

    def test_by_dates_people_and_ratings_that_the_items_hold(self, web):
        due, owner, stars = field(web, "date"), field(web, "person"), field(web, "rating")
        fill(web, due, {"Alpha": "2026-12-01", "Bravo": "2026-12-01", "Charlie": "2026-12-24"})
        fill(web, owner, {"Alpha": str(web.huda.id), "Bravo": str(web.sara.id)})
        fill(web, stars, {"Alpha": 5, "Bravo": 3, "Charlie": 5})
        assert groups(listed(web.sara, web, f"group_by={key(due)}")) == {
            "2026-12-01": ["Alpha", "Bravo"],
            str(date(2026, 12, 24)): ["Charlie"],
            "None": ["Delta"],
        }
        assert groups(listed(web.sara, web, f"group_by={key(owner)}")) == {
            str(web.huda.id): ["Alpha"],
            str(web.sara.id): ["Bravo"],
            "None": ["Charlie", "Delta"],
        }
        assert groups(listed(web.sara, web, f"group_by={key(stars)}")) == {
            "3": ["Bravo"],
            "5": ["Alpha", "Charlie"],
            "None": ["Delta"],
        }

    def test_each_row_holds_its_group(self, web):
        size = field(web, "dropdown", options=("Small",))
        small = str(size.choices["Small"].id)
        fill(web, size, {"Alpha": small})
        [row] = listed(web.sara, web, f"group_by={key(size)}")[small]["results"]
        assert row[key(size)] == small

    def test_under_a_property_of_plane_and_sorted_by_a_field(self, web):
        size, cost = field(web, "dropdown", options=("Small",)), field(web, "number")
        small = str(size.choices["Small"].id)
        fill(web, size, {"Alpha": small, "Bravo": small, "Charlie": small})
        fill(web, cost, {"Alpha": "3", "Bravo": "1", "Charlie": "2"})
        query = f"group_by=state_id&sub_group_by={key(size)}&order_by={key(cost)}"
        [state] = listed(web.sara, web, query).values()
        assert names(state["results"][small]["results"]) == ["Bravo", "Charlie", "Alpha"]

    def test_a_field_hidden_from_the_reader_is_left_out_like_an_unknown_one(self, web):
        salary = field(web, "dropdown", view="manager", options=("High",))
        fill(web, salary, {"Alpha": str(salary.choices["High"].id)})
        assert groups(listed(web.huda, web, f"group_by={key(salary)}")) == {
            str(salary.choices["High"].id): ["Alpha"],
            "None": ["Bravo", "Charlie", "Delta"],
        }
        unknown = f"customproperty_{uuid.uuid4()}"
        state = str(State.objects.get(project=web.project).id)
        for query in ("group_by={}&sub_group_by=priority", "group_by=state_id&sub_group_by={}"):
            hidden, missing = (
                get(web.sara, f"{W}projects/{web.project.id}/issues/?{query.format(k)}") for k in (key(salary), unknown)
            )
            assert hidden.status_code == missing.status_code == 200
            assert hidden.content == missing.content
        flat = get(web.sara, f"{W}projects/{web.project.id}/issues/?group_by={key(salary)}&sub_group_by=priority")
        assert (flat.json()["grouped_by"], flat.json()["sub_grouped_by"]) == (None, None)
        assert sorted(names(flat.json()["results"])) == ["Alpha", "Bravo", "Charlie", "Delta"]
        by_state = get(web.sara, f"{W}projects/{web.project.id}/issues/?group_by=state_id&sub_group_by={key(salary)}")
        assert (by_state.json()["grouped_by"], by_state.json()["sub_grouped_by"]) == ("state_id", None)
        assert groups(by_state.json()["results"]) == {state: ["Alpha", "Bravo", "Charlie", "Delta"]}

    def test_a_text_does_not_group_the_list(self, web):
        code = field(web, "text")
        fill(web, code, {"Alpha": "secret plan"})
        response = get(web.sara, f"{W}projects/{web.project.id}/issues/?group_by={key(code)}")
        assert response.status_code == 200
        assert response.json()["grouped_by"] is None
        assert b"secret plan" not in response.content

    def test_any_other_key_is_still_refused(self, web):
        response = get(web.sara, f"{W}projects/{web.project.id}/issues/?group_by=customproperty_x")
        assert response.status_code == 400


def one(user, web, query):
    """The names and the count of the items in one group, as the web loads more of it."""
    response = get(user, f"{W}projects/{web.project.id}/issues/?{query}")
    assert response.status_code == 200, response.content
    return sorted(names(response.json()["results"])), response.json()["total_count"]


EVERY_ITEM = (["Alpha", "Bravo", "Charlie", "Delta"], 4)


class TestOneGroup:
    """The web loads more of one group of a list grouped by a field with `field_group`, and of a sub group with
    `field_sub_group`, as `customproperty_<field ID>:<group>`."""

    def test_an_option_and_the_items_without_one(self, web):
        size = field(web, "dropdown", options=("Small", "Large"))
        small = str(size.choices["Small"].id)
        fill(web, size, {"Alpha": small, "Bravo": str(size.choices["Large"].id), "Charlie": small})
        assert one(web.sara, web, f"field_group={key(size)}:{small}") == (["Alpha", "Charlie"], 2)
        assert one(web.sara, web, f"field_group={key(size)}:None") == (["Delta"], 1)

    def test_labels_and_a_box_that_is_not_ticked(self, web):
        tags, done = field(web, "labels", options=("Red", "Blue")), field(web, "checkbox")
        red, blue = (str(tags.choices[name].id) for name in ("Red", "Blue"))
        fill(web, tags, {"Alpha": [red, blue], "Bravo": [blue]})
        fill(web, done, {"Alpha": True, "Bravo": False})
        assert one(web.sara, web, f"field_group={key(tags)}:{blue}") == (["Alpha", "Bravo"], 2)
        assert one(web.sara, web, f"field_group={key(tags)}:None") == (["Charlie", "Delta"], 2)
        assert one(web.sara, web, f"field_group={key(done)}:True") == (["Alpha"], 1)
        assert one(web.sara, web, f"field_group={key(done)}:False") == (["Bravo", "Charlie", "Delta"], 3)

    def test_dates_people_and_ratings(self, web):
        due, owner, stars = field(web, "date"), field(web, "person"), field(web, "rating")
        fill(web, due, {"Alpha": "2026-12-01", "Bravo": "2026-12-01", "Charlie": "2026-12-24"})
        fill(web, owner, {"Alpha": str(web.huda.id), "Bravo": str(web.sara.id)})
        fill(web, stars, {"Alpha": 5, "Bravo": 3, "Charlie": 5})
        assert one(web.sara, web, f"field_group={key(due)}:2026-12-01") == (["Alpha", "Bravo"], 2)
        assert one(web.sara, web, f"field_group={key(owner)}:{web.huda.id}") == (["Alpha"], 1)
        assert one(web.sara, web, f"field_group={key(stars)}:5") == (["Alpha", "Charlie"], 2)
        assert one(web.sara, web, f"field_group={key(stars)}:None") == (["Delta"], 1)

    def test_a_group_and_a_sub_group_together(self, web):
        size, done = field(web, "dropdown", options=("Small",)), field(web, "checkbox")
        small = str(size.choices["Small"].id)
        fill(web, size, {"Alpha": small, "Bravo": small})
        fill(web, done, {"Alpha": True})
        query = f"field_group={key(size)}:{small}&field_sub_group={key(done)}:False"
        assert one(web.sara, web, query) == (["Bravo"], 1)
        query = f"field_group=state_id:x&field_sub_group={key(done)}:True"
        assert one(web.sara, web, query) == (["Alpha"], 1)

    def test_a_group_that_no_value_can_be_matches_nothing(self, web):
        size, due, stars, done = (field(web, kind) for kind in ("dropdown", "date", "rating", "checkbox"))
        for group in (f"{key(size)}:small", f"{key(due)}:soon", f"{key(stars)}:many", f"{key(done)}:maybe"):
            assert one(web.sara, web, f"field_group={group}") == ([], 0), group

    def test_a_field_hidden_from_the_reader_or_unknown_is_ignored(self, web):
        salary = field(web, "dropdown", view="manager", options=("High",))
        high = str(salary.choices["High"].id)
        fill(web, salary, {"Alpha": high})
        assert one(web.huda, web, f"field_group={key(salary)}:{high}") == (["Alpha"], 1)
        code = field(web, "text")
        fill(web, code, {"Alpha": "secret plan"})
        for group in (key(salary), f"customproperty_{uuid.uuid4()}", key(code), "priority"):
            assert one(web.sara, web, f"field_group={group}:{high}") == EVERY_ITEM, group
            assert one(web.sara, web, f"field_sub_group={group}:None") == EVERY_ITEM, group

    def test_in_the_list_of_a_cycle(self, web):
        size = field(web, "dropdown", options=("Small",))
        small = str(size.choices["Small"].id)
        fill(web, size, {"Alpha": small})
        cycle = Cycle.objects.create(name="Sprint", project=web.project, owned_by=web.huda)
        for name in ("Alpha", "Bravo"):
            CycleIssue.objects.create(cycle=cycle, issue=web.items[name], project=web.project)
        address = f"{W}projects/{web.project.id}/cycles/{cycle.id}/cycle-issues/?field_group={key(size)}:None"
        assert names(listed(web.sara, web, None, address)) == ["Bravo"]


class TestEveryList:
    """Plane's other lists of work items go through the same functions."""

    @pytest.fixture
    def size(self, web):
        made = field(web, "dropdown", options=("Small",))
        fill(web, made, {"Alpha": str(made.choices["Small"].id)})
        made.small = str(made.choices["Small"].id)
        return made

    def test_cycles_modules_and_a_person(self, web, size):
        cycle = Cycle.objects.create(name="Sprint", project=web.project, owned_by=web.huda)
        module = Module.objects.create(name="Launch", project=web.project)
        for name in ("Alpha", "Bravo"):
            CycleIssue.objects.create(cycle=cycle, issue=web.items[name], project=web.project)
            ModuleIssue.objects.create(module=module, issue=web.items[name], project=web.project)
        Issue.objects.filter(id=web.items["Alpha"].id).update(created_by=web.sara)
        project = f"{W}projects/{web.project.id}/"
        query = f"group_by={key(size)}&order_by=-{key(size)}"
        both = {size.small: ["Alpha"], "None": ["Bravo"]}
        for address, expected in (
            (f"{project}cycles/{cycle.id}/cycle-issues/?{query}", both),
            (f"{project}modules/{module.id}/issues/?{query}", both),
            (f"{W}user-issues/{web.sara.id}/?{query}", {size.small: ["Alpha"]}),
        ):
            assert groups(listed(web.huda, web, None, address)) == expected, address

    def test_the_workspace_list_which_plane_only_sorts(self, web, size):
        cost = field(web, "number")
        fill(web, cost, {"Alpha": "2", "Charlie": "1"})
        assert names(listed(web.sara, web, None, f"{W}issues/?order_by={key(cost)}")) == [
            "Charlie",
            "Alpha",
            "Delta",
            "Bravo",
        ]

    def test_archived_items(self, web, size):
        Issue.objects.filter(id=web.items["Alpha"].id).update(archived_at=date(2026, 12, 1))
        results = listed(web.sara, web, None, f"{W}projects/{web.project.id}/archived-issues/?group_by={key(size)}")
        assert groups(results) == {size.small: ["Alpha"]}


class TestListScope:
    @pytest.mark.parametrize("archive", [False, True], ids=["cycle", "archive"])
    def test_headings_come_from_the_filtered_list(self, web, archive):
        private = Project.objects.create(name="Private", identifier="SEC", workspace=web.project.workspace, network=0)
        State.objects.create(name="Todo", project=private, group="unstarted", default=True, color="#000")
        web.items["Secret"] = Issue.objects.create(name="Secret", project=private)
        due = Field.objects.create(scope_type="organization", type="date", name_en="Due")
        due.choices = {}
        fill(web, due, {"Alpha": "2026-12-01", "Bravo": "2026-12-02", "Charlie": "2026-12-03", "Secret": "2031-01-01"})
        path = f"{W}projects/{web.project.id}/"
        Issue.objects.filter(id=web.items["Bravo"].id).update(priority="high")
        if archive:
            Issue.objects.filter(project=web.project).exclude(name="Charlie").update(archived_at=date(2026, 12, 4))
            path += "archived-issues/"
        else:
            cycle = Cycle.objects.create(name="Sprint", project=web.project, owned_by=web.huda)
            for name in ("Alpha", "Bravo", "Delta"):
                CycleIssue.objects.create(cycle=cycle, issue=web.items[name], project=web.project)
            path += f"cycles/{cycle.id}/cycle-issues/"

        query = f"{path}?group_by={key(due)}&priority=none"
        results = listed(web.sara, web, None, query)
        assert groups(results) == {"2026-12-01": ["Alpha"], "None": ["Delta"]}
        assert list(results) == ["2026-12-01", "None"]
        by_state = listed(web.sara, web, None, query + "&sub_group_by=state_id")
        assert list(by_state) == ["2026-12-01", "None"]
        assert groups(by_state["2026-12-01"]["results"]) == {str(web.items["Alpha"].state_id): ["Alpha"]}

    def test_archived_counts_in_a_group_and_subgroup(self, web):
        done = field(web, "checkbox")
        Issue.objects.filter(project=web.project).update(archived_at=date(2026, 12, 4))
        query = f"{W}projects/{web.project.id}/archived-issues/?group_by={key(done)}"
        group = listed(web.sara, web, None, query + "&sub_group_by=state_id")["False"]
        [state] = group["results"].values()
        assert group["total_results"] == state["total_results"] == 4
        assert listed(web.sara, web, None, query)["False"]["total_results"] == 4

    def test_group_key_must_match_the_whole_parameter(self, web):
        size = field(web, "dropdown")
        for end in ["%0A", "%20", "%27", "--", "__field__value"]:
            bad = f"{key(size)}{end}"
            for param in ("group_by", "group_by=state_id&sub_group_by"):
                response = get(web.sara, f"{W}projects/{web.project.id}/issues/?{param}={bad}")
                assert response.status_code == 400, (param, end, response.status_code)
