# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.test import RequestFactory

from orgdesk.core.errors import not_found_response
from orgdesk.org import changes, departments, teams
from orgdesk.req import types
from orgdesk.tests.desk import (  # noqa: F401
    ICON,
    NAME,
    both,
    caller,
    desk,
    draft,
    person,
    publish,
    question,
    refusal,
    send,
    set_people,
)
from orgdesk.tests.give import EVERYONE, ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-11.1")]

LIST = "portal/types/"


@pytest.fixture
def lina(make_user):
    return make_user("lina@example.com", display_name="Lina")


def names(user, q=""):
    """The names of the types in the list, by department."""
    response = caller(user)("GET", f"{LIST}?q={q}")
    assert response.status_code == 200, response.content
    return {
        group["department"]["name"]["label"]: [type["name"]["label"] for type in group["types"]]
        for group in response.json()["results"]
    }


def one(user, type):
    response = caller(user)("GET", f"{LIST}{type.id}/")
    assert response.status_code == 200, response.content
    return response.json()


def is_unknown(response):
    return (response.status_code, response.content) == (404, not_found_response(RequestFactory().get("/")).content)


def test_what_the_window_gets(desk):  # noqa: F811
    place = {"id": str(desk.it.id), "code": "IT", "name": {"en": "IT", "ar": "تقنية المعلومات", "label": "IT"}}
    named = {"id": str(desk.laptop.id), "name": {**NAME, "label": "New laptop"}, "icon": ICON}
    listed = caller(desk.sara)("GET", LIST).json()
    print("\ntypes:", json.dumps(listed, ensure_ascii=False))
    assert listed == {"results": [{"department": place, "types": [{**named, "steps": 0}]}]}

    answer = one(desk.sara, desk.laptop)
    print("type:", json.dumps(answer, ensure_ascii=False))
    asked = types.questions_of(types.definition(desk.laptop))
    [section] = answer.pop("form")["sections"]
    assert answer == {
        **named,
        "department": place,
        "version": 1,
        "steps": [],
        "readers": {
            "groups": [
                {"kind": "you", "items": [{"label": "Sara", "count": None}]},
                # Mona manages IT, and the Manager role resolves too (design 6.5).
                {"kind": "resolvers", "items": [{"label": "Mona", "count": None}, {"label": "Omar", "count": None}]},
                {"kind": "managers", "items": [{"label": "Mona", "count": None}]},
            ],
            "admins_can_read": False,
        },
        "help_links": [],
    }
    title = {**both("About the laptop", "عن الحاسوب"), "label": "About the laptop"}
    assert (section["key"], section["title"]) == ("s1", title)
    assert section["questions"][0] == {
        "key": "key of text",
        "field_id": asked[0]["field_id"],
        "type": "text",
        "label": {**both("Model", "الطراز"), "label": "Model"},
        "help": {**both("As on the list.", "كما في القائمة."), "label": "As on the list."},
        "required": True,
        "options": [],
    }
    assert [each["type"] for each in section["questions"]] == [each["type"] for each in asked]
    assert section["questions"][4]["options"] == [
        {"id": each["id"], "label": {**each["label"], "label": each["label"]["en"]}} for each in asked[4]["options"]
    ]


class TestList:
    def test_shows_what_the_person_may_send(self, desk, lina):  # noqa: F811
        with changes.change(desk.mona, "test") as ch:
            team = teams.create(ch, name_en="Design")
            teams.add_member(ch, team, lina)
            departments.add_member(ch, desk.it, lina)
        for entry in (
            person(lina),
            {"kind": "team", "id": team.id},
            {"kind": "department", "id": desk.it.id},
            EVERYONE,
        ):
            with changes.change(desk.mona, "test") as ch:
                set_people(ch, desk.laptop, requesters=[entry])
            assert names(lina) == {"IT": ["New laptop"]}
            assert one(lina, desk.laptop)["version"] == 1
            others = names(desk.sara)
            response = caller(desk.sara)("GET", f"{LIST}{desk.laptop.id}/")
            if entry == EVERYONE:
                assert (others, response.status_code) == ({"IT": ["New laptop"]}, 200)
            else:
                assert others == {}
                assert is_unknown(response)

    def test_is_in_the_order_of_the_names_shown(self, desk, workspace):  # noqa: F811
        with changes.change(workspace.owner) as ch:
            hr = departments.create(ch, code="HR", name_en="human resources", name_ar="الموارد البشرية")
        listed = [person(desk.omar)]
        give(desk.omar, "resolver", {"department": hr.id})
        for name in (both("Zip drive", "أ"), both("access card", "ب")):
            publish(desk.mona, desk.it, name, resolvers=listed)
        publish(workspace.owner, hr, both("Leave", "إجازة"), resolvers=listed)
        assert list(names(desk.sara).items()) == [
            ("human resources", ["Leave"]),
            ("IT", ["access card", "New laptop", "Zip drive"]),
        ]
        desk.sara.profile.language = "ar"
        desk.sara.profile.save()
        assert list(names(desk.sara).items()) == [
            ("الموارد البشرية", ["إجازة"]),
            ("تقنية المعلومات", ["أ", "ب", "حاسوب جديد"]),
        ]

    def test_is_searched_in_both_languages(self, desk, workspace):  # noqa: F811
        with changes.change(workspace.owner) as ch:
            hr = departments.create(ch, code="HR", name_en="Human resources")
        give(desk.omar, "resolver", {"department": hr.id})
        publish(workspace.owner, hr, both("Leave", "إجازة"), resolvers=[person(desk.omar)])
        laptop, leave = {"IT": ["New laptop"]}, {"Human resources": ["Leave"]}
        for q, expected in {
            "LAPTOP": laptop,
            "حاسوب": laptop,
            "تقنية": laptop,
            "human": leave,
            "%20leave%20": leave,
            "%25": {},
            "e": laptop | leave,
        }.items():
            assert names(desk.sara, q) == expected, q
        assert refusal(caller(desk.sara)("GET", f"{LIST}?q=%00")) == (422, "invalid")

    def test_costs_the_same_for_any_number_of_types(self, desk, django_assert_max_num_queries):  # noqa: F811
        call = caller(desk.sara)
        call("GET", LIST)
        with django_assert_max_num_queries(50) as few:
            call("GET", LIST)
        for number in range(3):
            publish(desk.mona, desk.it, both(f"Laptop {number}"), resolvers=[person(desk.omar)])
        with django_assert_max_num_queries(len(few)):
            assert len(names_of(call)) == 4


def names_of(call):
    return call("GET", LIST).json()["results"][0]["types"]


@pytest.mark.fr("FR-09.4")
def test_a_draft_and_a_retired_type_are_there_for_nobody(desk):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        never_published = types.create(ch, desk.it, both("Phone"), ICON)
        set_people(ch, never_published, requesters=[EVERYONE])
        types.retire(ch, desk.laptop)
    for user in (desk.sara, desk.omar, desk.mona):
        assert names(user) == {}
        for type_id in (never_published.id, desk.laptop.id, uuid.uuid4()):
            assert is_unknown(caller(user)("GET", f"{LIST}{type_id}/"))


@pytest.mark.fr("FR-09.4")
def test_the_form_is_the_published_one(desk):  # noqa: F811
    before = one(desk.sara, desk.laptop)
    with changes.change(desk.mona, "test") as ch:
        types.save_draft(ch, desk.laptop, draft(question("text", both("Anything else?"))))
    assert one(desk.sara, desk.laptop) == before
    with changes.change(desk.mona, "test") as ch:
        types.publish(ch, desk.laptop)
    after = one(desk.sara, desk.laptop)
    assert after["version"] == 2
    assert [each["label"]["en"] for each in after["form"]["sections"][0]["questions"]] == ["Anything else?"]


@pytest.mark.fr("FR-11.7")
class TestReaders:
    def groups(self, user, type):
        return {group["kind"]: group["items"] for group in one(user, type)["readers"]["groups"]}

    def test_are_those_who_can_read_it(self, desk, lina, make_user):  # noqa: F811
        """Who is on the list of resolvers holds the role on the type. A team is told by name and size only."""
        gone = make_user("gone@example.com", display_name="Gone")
        with changes.change(desk.mona, "test") as ch:
            finance = teams.create(ch, name_en="Finance", name_ar="المالية")
            for user in (desk.omar, gone):
                teams.add_member(ch, finance, user)
            departments.add_member(ch, desk.it, lina)
            viewers = [{"kind": "team", "id": finance.id}, {"kind": "department", "id": desk.it.id}, person(lina)]
            set_people(
                ch,
                desk.laptop,
                resolvers=[person(desk.omar), person(lina), person(desk.mona)],
                viewers=[*viewers, person(gone), EVERYONE],
            )
            types.update(ch, desk.laptop, admins_can_read=True)
        gone.is_active = False
        gone.save()
        assert self.groups(desk.sara, desk.laptop) == {
            "you": [{"label": "Sara", "count": None}],
            "resolvers": [
                {"label": "Lina", "count": None},
                {"label": "Mona", "count": None},
                {"label": "Omar", "count": None},
            ],
            "managers": [{"label": "Mona", "count": None}],
            "viewers": [
                {"label": "Everyone", "count": None},
                {"label": "Finance", "count": 1},
                {"label": "IT", "count": 1},
                {"label": "Lina", "count": None},
            ],
        }
        assert one(desk.sara, desk.laptop)["readers"]["admins_can_read"] is True
        desk.sara.profile.language = "ar"
        desk.sara.profile.save()
        assert {"label": "المالية", "count": 1} in self.groups(desk.sara, desk.laptop)["viewers"]


@pytest.mark.fr("FR-04.13")
class TestPrivacy:
    def test_an_org_admin_is_an_employee_like_any_other(self, desk, lina):  # noqa: F811
        give(lina, "admin", ORG)
        with changes.change(desk.mona, "test") as ch:
            set_people(ch, desk.laptop, requesters=[person(desk.sara)])
        assert names(lina) == names(desk.mona) == {}
        for type_id in (desk.laptop.id, uuid.uuid4()):
            assert is_unknown(caller(lina)("GET", f"{LIST}{type_id}/"))

    def test_neither_answer_tells_who_asked_for_what(self, desk, lina):  # noqa: F811
        before = [caller(lina)("GET", path).content for path in (LIST, f"{LIST}{desk.laptop.id}/")]
        send(desk.sara, desk.laptop)
        assert [caller(lina)("GET", path).content for path in (LIST, f"{LIST}{desk.laptop.id}/")] == before
        assert b"Sara" not in b"".join(before)
