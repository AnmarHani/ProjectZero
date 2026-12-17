# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.test import Client, RequestFactory

from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.errors import not_found_response
from orgdesk.items.field_models import Field, FieldOption, ItemType
from orgdesk.org import changes, departments, groups
from orgdesk.req import types
from orgdesk.req.models import RequestType, TypeVersion
from orgdesk.tests.give import EVERYONE, ORG, give
from plane.db.models import IssueType

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-09.2")]

ICON = {"in_use": "icon", "icon": {"name": "laptop", "color": "#6d7b8a"}}
EMOJI = {"in_use": "emoji", "emoji": {"value": "128187"}}
NAME = {"en": "New laptop", "ar": "حاسوب جديد"}


@pytest.fixture
def it(workspace):
    with changes.change(workspace.owner) as ch:
        return departments.create(ch, code="IT", name_en="IT")


@pytest.fixture
def sara(make_user, it):
    """Manages the department."""
    sara = make_user("sara@example.com", display_name="Sara")
    give(sara, "department_manager", {"department": it.id})
    return sara


@pytest.fixture
def omar(make_user, it):
    """Resolves requests there."""
    omar = make_user("omar@example.com", display_name="Omar")
    give(omar, "resolver", {"department": it.id})
    return omar


def caller(user):
    client = Client()
    client.force_login(user)
    return lambda method, path, body=None: client.generic(
        method, f"/api/od/{path}", "" if body is None else json.dumps(body), "application/json"
    )


@pytest.fixture
def call(sara):
    """Sara calls an address."""
    return caller(sara)


@pytest.fixture
def address(call, it):
    """Of a new request type."""
    made = call("POST", f"departments/{it.id}/request-types/", {"name": NAME, "icon": ICON})
    assert made.status_code == 201, made.content
    return f"request-types/{made.json()['id']}/"


def both(en, ar=""):
    return {"en": en, "ar": ar}


def question(type, text="Why?", options=(), **kw):
    return {
        "key": f"key of {type}",
        "field_id": None,
        "type": type,
        "label": both(text),
        "help": both(""),
        "required": False,
        "options": [
            {"key": f"key of {option or 'nothing'}"[:17], "id": None, "label": both(option)} for option in options
        ],
        **kw,
    }


def draft(*questions, **kw):
    section = {"key": "s1", "title": both("About the laptop", "عن الحاسوب"), "questions": list(questions)}
    return {"form": {"sections": [section]}, "chain": {"steps": []}} | kw


ONE_OF_EACH = draft(
    question("text", label=both("Model", "الطراز"), required=True),
    question("long_text", "Why do you need it?", help=both("Two sentences are enough.", "تكفي جملتان.")),
    question("number", "Price"),
    question("date", "Needed by"),
    question("dropdown", "Screen", ["13 inch", "15 inch"]),
    question("checkbox", "My manager agrees"),
)


def person(user):
    return {"kind": "person", "id": str(user.id)}


def refusal(response):
    return response.status_code, response.json()["code"]


def problems(response, code):
    assert refusal(response) == (422, code)
    return response.json()["details"]["problems"]


def ready(call, address, omar, form=ONE_OF_EACH):
    """Give the type what it needs to be published."""
    response = call("PATCH", address, {"draft": form, "people": {"resolvers": [person(omar)]}})
    assert response.status_code == 200, response.content


@pytest.mark.fr("FR-09.1")
class TestType:
    def test_from_first_to_last(self, call, it, omar):
        place = f"departments/{it.id}/request-types/"
        assert call("GET", place).json() == {"results": []}
        made = call("POST", place, {"name": NAME, "icon": ICON})
        type = made.json()
        summary = {
            "id": type["id"],
            "department_id": str(it.id),
            "name": {**NAME, "label": "New laptop"},
            "icon": ICON,
            "state": "draft",
            "version": None,
            "unpublished_changes": False,
            "updated_at": type["updated_at"],
        }
        assert (made.status_code, type) == (
            201,
            {
                **summary,
                "draft": {"form": {"sections": []}, "chain": {"steps": []}},
                "people": {"requesters": [], "resolvers": [], "viewers": [], "resolvers_not_eligible": []},
                "admins_can_read": False,
            },
        )
        address = f"request-types/{type['id']}/"
        assert call("GET", address).json() == type
        assert call("GET", place).json() == {"results": [summary]}

        lists = {"requesters": [EVERYONE], "resolvers": [person(omar)]}
        saved = call("PATCH", address, {"draft": ONE_OF_EACH, "people": lists, "admins_can_read": True})
        assert saved.status_code == 200, saved.content
        published = call("POST", f"{address}publish/", {})
        assert published.status_code == 200, published.content
        answer = call("GET", address).json()
        assert answer == published.json()
        assert (answer["state"], answer["version"], answer["unpublished_changes"]) == ("published", 1, False)
        assert answer["admins_can_read"] is True
        assert answer["people"] == {
            "requesters": [{"kind": "everyone", "label": "Everyone"}],
            "resolvers": [{**person(omar), "label": "Omar"}],
            "viewers": [],
            "resolvers_not_eligible": [],
        }

        retired = call("POST", f"{address}retire/").json()
        assert (retired["state"], retired["version"]) == ("retired", 1)
        assert call("POST", f"{address}retire/").json() == retired
        again = call("POST", f"{address}publish/", {}).json()
        assert (again["state"], again["version"]) == ("published", 2)

    def test_the_list_is_sorted_by_the_name_shown(self, call, it, sara):
        for name in (both("beta", "أ"), both("Gamma", "ج"), both("", "ب"), both("Alpha")):
            assert call("POST", f"departments/{it.id}/request-types/", {"name": name, "icon": EMOJI}).status_code == 201

        def labels():
            return [
                row["name"]["label"] for row in call("GET", f"departments/{it.id}/request-types/").json()["results"]
            ]

        assert labels() == ["Alpha", "beta", "Gamma", "ب"]
        sara.profile.language = "ar"
        sara.profile.save()
        assert labels() == ["Alpha", "أ", "ب", "ج"]

    def test_name_and_icon_are_changed_in_planes_row_too(self, call, address):
        answer = call("PATCH", address, {"name": both("", "حاسوب"), "icon": EMOJI}).json()
        assert (answer["name"], answer["icon"]) == ({"en": "", "ar": "حاسوب", "label": "حاسوب"}, EMOJI)
        assert IssueType.objects.values_list("name", "logo_props").get() == ("حاسوب", EMOJI)
        assert call("PATCH", address, {"name": both("Laptop ")}).json()["icon"] == EMOJI
        assert ItemType.objects.values_list("name_en", "name_ar").get() == ("Laptop ", "")

    @pytest.mark.parametrize("name", [both(""), both("  ", "\n")])
    def test_needs_a_name(self, call, it, address, name):
        for response in (
            call("POST", f"departments/{it.id}/request-types/", {"name": name, "icon": ICON}),
            call("PATCH", address, {"name": name}),
        ):
            assert refusal(response) == (422, "no_name")
            assert response.json()["message"] == "A request type needs a name in at least one language."
        assert RequestType.objects.count() == 1

    @pytest.mark.parametrize(
        "change",
        [
            {"name": both("x" * 256)},
            {"name": both("a\x00b")},
            {"name": "Laptop"},
            {"icon": {}},
            {"icon": {"in_use": "icon"}},
            {"icon": {**ICON, **EMOJI}},
            {"icon": {"in_use": "image", "image": {"url": "https://example.com"}}},
            {"icon": {"in_use": "icon", "icon": {"name": "x" * 51, "color": "#6d7b8a"}}},
            {"icon": {"in_use": "icon", "icon": {"name": "x", "color": "red"}}},
            {"icon": {"in_use": "emoji", "emoji": {"value": ""}}},
            {"admins_can_read": None},
            {"draft": None},
            {"draft": {"form": {"sections": []}}},
            {"draft": draft(question("text", "a\x00b"))},
            {"draft": draft({"key": "q"})},
            {"draft": draft(chain={"steps": [{"name": "Manager"}]})},
            {"people": {"viewers": None}},
            {"people": {"viewers": [{"kind": "person"}]}},
            {"people": {"viewers": [{"kind": "group", "id": str(uuid.uuid4())}]}},
        ],
    )
    def test_what_is_not_understood_changes_nothing(self, call, address, change):
        before = call("GET", address).json()
        assert refusal(call("PATCH", address, change)) == (422, "invalid")
        assert call("GET", address).json() == before

    def test_one_that_was_never_published_is_deleted_with_all_it_has(self, call, address, omar):
        ready(call, address, omar)
        assert refusal(call("POST", f"{address}retire/")) == (409, "type_not_published")
        assert call("DELETE", address).status_code == 204
        for model in (RequestType, ItemType, IssueType, Field, FieldOption):
            assert not model._base_manager.exists(), model
        assert call("GET", address).status_code == 404

    def test_one_that_was_published_is_only_retired(self, call, address, omar):
        ready(call, address, omar)
        call("POST", f"{address}publish/")
        for _ in range(2):
            response = call("DELETE", address)
            assert refusal(response) == (409, "type_was_published")
            assert response.json()["message"] == "This request type was published, so it can only be retired."
            call("POST", f"{address}retire/")
        assert call("GET", address).status_code == 200


class TestDraft:
    def test_every_question_and_option_gets_its_id_once(self, call, address):
        first = call("PATCH", address, {"draft": ONE_OF_EACH}).json()["draft"]
        [section] = first["form"]["sections"]
        ids = [each["field_id"] for each in section["questions"]]
        assert set(ids) == set(map(str, Field.objects.values_list("id", flat=True)))
        options = section["questions"][4]["options"]
        assert [option["id"] for option in options] == [
            str(id) for id in FieldOption.objects.order_by("position").values_list("id", flat=True)
        ]

        without_ids = json.loads(json.dumps(first))
        for each in without_ids["form"]["sections"][0]["questions"]:
            each["field_id"] = None
            for option in each["options"]:
                option["id"] = None
        assert without_ids == ONE_OF_EACH, "everything else comes back as it was sent, with its key"

        second = json.loads(json.dumps(first))
        second["form"]["sections"][0]["questions"].reverse()
        second["form"]["sections"][0]["questions"][0]["label"] = both("She agrees")
        assert call("PATCH", address, {"draft": second}).json()["draft"] == second
        assert (Field.objects.count(), FieldOption.objects.count()) == (6, 2)

    def test_is_saved_while_it_is_being_written(self, call, address):
        """The page shows what was saved, so the space before the next word has to be there."""
        half = draft(question("text", "When do "), question("dropdown", "", [""]))
        half["form"]["sections"].append({"key": "s2", "title": both(""), "questions": []})
        saved = call("PATCH", address, {"draft": half}).json()["draft"]["form"]["sections"]
        assert saved[0]["questions"][0]["label"] == both("When do ")
        assert (saved[0]["questions"][1]["options"][0]["label"], saved[1]["questions"]) == (both(""), [])

    @pytest.mark.parametrize(
        ("form", "expected"),
        [
            (
                draft(question("text", "x" * 256), question("dropdown", "Size", ["y" * 256])),
                [("key of text", "too_long"), (f"key of {'y' * 10}", "too_long")],
            ),
            (draft(question("number", help=both("", "x" * 256))), [("key of number", "too_long")]),
            (
                draft(question("money"), question("formula")),
                [("key of money", "unknown_type"), ("key of formula", "unknown_type")],
            ),
            (draft(question("text"), question("text")), [("key of text", "key_used_twice")]),
            (draft(question("text", key="s1")), [("s1", "key_used_twice")]),
            (draft(question("dropdown", "Size", map(str, range(51)))), [("key of dropdown", "too_many_options")]),
            (draft(*(question("text", key=str(n)) for n in range(101))), [("100", "too_many_questions")]),
            (
                draft(form={"sections": [{"key": str(n), "title": both(""), "questions": []} for n in range(21)]}),
                [("20", "too_many_sections")],
            ),
        ],
    )
    def test_says_what_cannot_be_saved(self, call, address, form, expected):
        response = call("PATCH", address, {"draft": form, "name": both("Other")})
        assert problems(response, "invalid_draft") == [{"key": key, "code": code} for key, code in expected]
        answer = call("GET", address).json()
        assert (answer["draft"]["form"], answer["name"]["en"]) == ({"sections": []}, "New laptop")
        assert not Field.objects.exists()

    def test_takes_as_much_as_the_page_offers(self, call, address):
        questions = [question("text", "x" * 255, key=str(n)) for n in range(99)]
        sections = [{"key": f"s{n}", "title": both(""), "questions": []} for n in range(20)]
        sections[0]["questions"] = [*questions, question("dropdown", "Size", map(str, range(50)))]
        assert call("PATCH", address, {"draft": draft(form={"sections": sections})}).status_code == 200

    def test_the_type_of_a_question_stays(self, call, address):
        saved = call("PATCH", address, {"draft": draft(question("text"))}).json()["draft"]
        saved["form"]["sections"][0]["questions"][0]["type"] = "number"
        assert refusal(call("PATCH", address, {"draft": saved})) == (409, "field_type_fixed")


def step(key="st1", *approvers, name=None, rule="all"):
    return {"key": key, "name": name or both("Manager", "المدير"), "rule": rule, "approvers": list(approvers)}


def with_steps(*steps):
    return draft(question("text"), chain={"steps": list(steps)})


MANAGER = {"kind": "role", "role": "requester_manager"}


@pytest.mark.fr("FR-12.1")
@pytest.mark.fr("FR-12.2")
@pytest.mark.fr("FR-12.3")
class TestSteps:
    def test_are_kept_as_they_were_written(self, call, address, omar, it, workspace):
        with changes.change(workspace.owner) as ch:
            group = groups.create(ch, name_en="Finance")
        mixed = [person(omar), {"kind": "group", "id": str(group.id)}, {"kind": "role", "role": "department_manager"}]
        written = with_steps(step("st1", MANAGER), step("st2", *mixed, rule="any"), step("st3", name=both("")))
        saved = call("PATCH", address, {"draft": written})
        assert saved.status_code == 200, saved.content
        assert call("GET", address).json()["draft"]["chain"] == written["chain"]

    @pytest.mark.parametrize(
        "wrong",
        [
            step(rule="most"),
            step("st1", {"kind": "department", "id": str(uuid.uuid4())}),
            step("st1", {"kind": "everyone"}),
            step("st1", {"kind": "person"}),
            step("st1", {"kind": "person", "id": "omar"}),
            step("st1", {"kind": "role", "role": "king"}),
            step("st1", {**MANAGER, "id": str(uuid.uuid4())}),
            step("st1", *([MANAGER] * 51)),
        ],
    )
    def test_takes_nothing_else_for_an_approver(self, call, address, wrong):
        assert refusal(call("PATCH", address, {"draft": with_steps(wrong)})) == (422, "invalid")

    @pytest.mark.parametrize(
        ("steps", "expected"),
        [
            ([step(str(n)) for n in range(11)], [("10", "too_many_steps")]),
            ([step("a"), step("a")], [("a", "key_used_twice")]),
            ([step("a", name=both("", "x" * 256))], [("a", "too_long")]),
        ],
    )
    def test_says_what_cannot_be_saved(self, call, address, steps, expected):
        response = call("PATCH", address, {"draft": with_steps(*steps)})
        assert problems(response, "invalid_draft") == [{"key": key, "code": code} for key, code in expected]

    def test_publishing_says_what_is_missing_in_which_step(self, call, address, omar, sara, make_user):
        gone = make_user("gone@example.com")
        steps = [step("st1", MANAGER, person(sara)), step("st2", name=both(" ")), step("st3", person(gone))]
        steps.append(step("st4", {"kind": "group", "id": str(uuid.uuid4())}))
        ready(call, address, omar, with_steps(*steps))
        type(gone).objects.filter(id=gone.id).update(is_active=False)
        assert problems(call("POST", f"{address}publish/"), "cannot_publish") == [
            {"code": "step_without_name", "key": "st2"},
            {"code": "step_without_approver", "key": "st2"},
            {"code": "approver_gone", "key": "st3"},
            {"code": "approver_gone", "key": "st4"},
        ]
        call("PATCH", address, {"draft": with_steps(step("st1", MANAGER, person(sara)))})
        assert call("POST", f"{address}publish/", {"reason": "I pay for it"}).json()["version"] == 1


@pytest.mark.fr("FR-09.4")
class TestPublish:
    def test_says_everything_that_is_missing(self, call, address):
        assert problems(call("POST", f"{address}publish/"), "cannot_publish") == [
            {"code": "no_resolver"},
            {"code": "empty_form"},
        ]
        ItemType.objects.update(name_en=" ", name_ar="")
        empty = draft(question("text", " "), question("dropdown", "Size", ["", "Large"]), question("date", ""))
        empty["form"]["sections"].append(
            {"key": "s2", "title": both(""), "questions": [question("dropdown", "Colour", key="colour")]}
        )
        call("PATCH", address, {"draft": empty})
        response = call("POST", f"{address}publish/", {})
        assert problems(response, "cannot_publish") == [
            {"code": "no_name"},
            {"code": "no_resolver"},
            {"code": "empty_label", "key": "key of text"},
            {"code": "empty_label", "key": "key of nothing"},
            {"code": "empty_label", "key": "key of date"},
            {"code": "dropdown_without_options", "key": "colour"},
        ]
        assert call("GET", address).json()["state"] == "draft"
        assert not TypeVersion.objects.exists()

    @pytest.mark.fr("FR-09.6")
    @pytest.mark.fr("FR-09.7")
    def test_the_list_and_the_role_make_a_resolver(self, call, address, omar, make_user):
        lina = make_user("lina@example.com", display_name="Lina")
        people = {"resolvers": [person(lina)]}
        answer = call("PATCH", address, {"draft": ONE_OF_EACH, "people": people}).json()
        assert answer["people"]["resolvers_not_eligible"] == [{"id": str(lina.id), "display_name": "Lina"}]
        assert problems(call("POST", f"{address}publish/"), "cannot_publish") == [{"code": "no_resolver"}]

        people["resolvers"].append(person(omar))
        answer = call("PATCH", address, {"people": people}).json()
        assert [entry["label"] for entry in answer["people"]["resolvers"]] == ["Lina", "Omar"]
        assert call("POST", f"{address}publish/").status_code == 200
        assert types.resolvers(RequestType.objects.get()) == {omar.id}

    def test_says_when_the_draft_is_ahead(self, call, address, omar, it):
        def state(answer):
            return answer["state"], answer["version"], answer["unpublished_changes"]

        ready(call, address, omar)
        published = call("POST", f"{address}publish/").json()
        assert state(published) == ("published", 1, False)
        lists = {"viewers": [person(omar)]}
        at_once = {"name": both("Laptop"), "icon": EMOJI, "admins_can_read": True, "people": lists}
        assert state(call("PATCH", address, at_once).json()) == ("published", 1, False), "no part of a version"

        form = published["draft"]
        form["form"]["sections"][0]["title"] = both("Laptop")
        assert state(call("PATCH", address, {"draft": form}).json()) == ("published", 1, True)
        [row] = call("GET", f"departments/{it.id}/request-types/").json()["results"]
        assert state(row) == ("published", 1, True)
        assert state(call("POST", f"{address}publish/").json()) == ("published", 2, False)


@pytest.mark.fr("FR-09.6")
class TestPeople:
    def test_each_list_is_changed_alone(self, call, address, omar, it, sara):
        with changes.change(sara) as ch:
            group = groups.create(ch, name_en="Approvers")
        of_group, of_it = {"kind": "group", "id": str(group.id)}, {"kind": "department", "id": str(it.id)}

        def lists(**people):
            response = call("PATCH", address, {"people": people})
            assert response.status_code == 200, response.content
            return [response.json()["people"][name] for name in ("requesters", "resolvers", "viewers")]

        requesters = [{**of_it, "label": "IT"}, {**of_group, "label": "Approvers"}]
        assert lists(requesters=[of_group, of_it, of_group]) == [requesters, [], []]
        viewers = [{**person(omar), "label": "Omar"}]
        assert lists(viewers=[person(omar)]) == [requesters, [], viewers]
        assert lists(requesters=[]) == [[], [], viewers]
        assert lists() == [[], [], viewers]

    def test_whoever_is_deactivated_is_not_listed(self, call, address, omar, make_user):
        """The page sends back the list it was given, and a person who left cannot be put on one."""
        lina = make_user("lina@example.com", display_name="Lina")
        call("PATCH", address, {"people": {"resolvers": [person(omar), person(lina)]}})
        lina.is_active = False
        lina.save()
        people = call("GET", address).json()["people"]
        assert people["resolvers"] == [{**person(omar), "label": "Omar"}]
        assert people["resolvers_not_eligible"] == []
        assert call("PATCH", address, {"people": {"resolvers": people["resolvers"]}}).status_code == 200

    @pytest.mark.fr("FR-04.12")
    @pytest.mark.parametrize("name", ["resolvers", "viewers"])
    def test_putting_oneself_on_a_list_needs_a_reason(self, call, address, sara, it, name):
        change = {"people": {name: [person(sara)]}}
        response = call("PATCH", address, change)
        assert refusal(response) == (422, "reason_required")
        kind = {"resolvers": "resolves", "viewers": "views"}[name]
        line = {"kind": kind, "id": address.split("/")[1], "place": {"department": str(it.id)}}
        assert response.json()["details"] == {"grows": [{**line, "label": "IT"}]}
        assert call("GET", address).json()["people"][name] == []

        assert call("PATCH", address, {**change, "reason": "I do this work"}).status_code == 200
        entry = AuditEntry.objects.get(action="access.self_granted")
        assert (entry.reason, entry.after) == ("I do this work", {"grows": [line]})
        assert call("PATCH", address, change).status_code == 200, "nothing more than before"

    @pytest.mark.fr("FR-04.12")
    def test_also_by_name_besides_a_group(self, call, address, sara):
        with changes.change(sara, "test") as ch:
            group = groups.create(ch, name_en="Team")
            groups.add_member(ch, group, sara)
        team = {"kind": "group", "id": str(group.id)}
        assert refusal(call("PATCH", address, {"people": {"viewers": [team]}})) == (422, "reason_required")
        call("PATCH", address, {"people": {"viewers": [team]}, "reason": "x"})
        with_name = {"people": {"viewers": [team, person(sara)]}}
        assert refusal(call("PATCH", address, with_name)) == (422, "reason_required"), "it stays after the group"

    def test_requesting_is_no_access(self, call, address, sara):
        assert call("PATCH", address, {"people": {"requesters": [EVERYONE, person(sara)]}}).status_code == 200

    @pytest.mark.fr("FR-03.1")
    def test_a_group_on_a_list_is_not_deleted(self, call, address, sara, it, make_user):
        with changes.change(sara) as ch:
            group = groups.create(ch, name_en="Approvers")
        of_group = [{"kind": "group", "id": str(group.id)}]
        call("PATCH", address, {"people": {"requesters": of_group, "viewers": of_group}})
        admin = make_user("admin@example.com")
        give(admin, "org_admin", ORG)
        response = caller(admin)("DELETE", f"groups/{group.id}/")
        assert refusal(response) == (409, "group_in_use")
        use = {"kind": "request_type", "place": {"department": str(it.id)}, "label": "IT"}
        assert response.json()["details"] == {
            "uses": [{**use, "role": "Can send requests"}, {**use, "role": "Can view requests"}],
            "hidden": {},
        }
        assert "laptop" not in response.content.decode().lower(), "which types there are is for their managers"
        call("PATCH", address, {"people": {"requesters": [], "viewers": []}})
        assert caller(admin)("DELETE", f"groups/{group.id}/").status_code == 204


@pytest.mark.fr("FR-06.1")
def test_each_change_is_recorded_once_and_without_texts(call, address, omar, it, sara):
    def recorded():
        entries = AuditEntry.objects.filter(target_type="request_type").order_by("id")[before:]
        return [(entry.action, entry.before, entry.after) for entry in entries]

    before = 0
    assert recorded() == [("request_type.created", None, None)]
    before = 1
    ready(call, address, omar)
    type = RequestType.objects.get()
    resolvers = str(type.resolver_audience_id)
    assert recorded() == [
        ("request_type.changed", None, {"parts": ["draft"]}),
        ("request_type.changed", {"resolvers": None}, {"parts": ["resolvers"], "resolvers": resolvers}),
    ]
    before = 3
    same = {"name": NAME, "icon": ICON, "draft": type.draft, "admins_can_read": False}
    call("PATCH", address, {**same, "people": {"resolvers": [person(omar)]}})
    assert recorded() == [], "nothing is different"
    call("PATCH", address, {"name": both("Secret laptop"), "icon": EMOJI, "admins_can_read": True, "reason": "A wish"})
    call("POST", f"{address}publish/")
    call("POST", f"{address}retire/")
    call("POST", f"{address}retire/")
    parts = ["name", "icon", "admins_can_read"]
    assert recorded() == [
        ("request_type.changed", {"admins_can_read": False}, {"parts": parts, "admins_can_read": True}),
        ("request_type.published", None, {"version": 1}),
        ("request_type.retired", None, None),
    ]
    before = 6
    type.draft["form"]["sections"][0]["title"]["en"] = "Secret laptop"
    assert call("PATCH", address, {"draft": type.draft}).json()["draft"] == type.draft
    assert recorded() == [], "the page saves while somebody writes, and this person was recorded a moment ago"
    entries = AuditEntry.objects.filter(target_type="request_type")
    assert {(entry.target_id, entry.department_id, entry.actor_id) for entry in entries} == {
        (str(type.id), it.id, sara.id)
    }
    assert "laptop" not in json.dumps(list(entries.values()), default=str).lower()


@pytest.mark.fr("FR-04.13")
def test_for_everyone_else_it_does_not_exist(call, address, it, omar, make_user, workspace):
    """Not for the manager of another department, a resolver who is on its list, or an org admin."""
    ready(call, address, omar)
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="HR")
    lina, admin = make_user("lina@example.com"), make_user("admin@example.com")
    give(lina, "department_manager", {"department": hr.id})
    give(admin, "org_admin", ORG)
    before = (RequestType.objects.values().get(), AuditEntry.objects.count())
    not_found = (404, not_found_response(RequestFactory().get("/")).content)
    for someone in (lina, omar, admin):
        ask = caller(someone)
        for path in (address, f"request-types/{uuid.uuid4()}/"):
            for method, end, body in (
                ("GET", "", None),
                ("PATCH", "", {"name": both("Mine")}),
                ("PATCH", "", {"draft": "what"}),
                ("DELETE", "", None),
                ("POST", "publish/", {"reason": "x"}),
                ("POST", "retire/", None),
            ):
                response = ask(method, path + end, body)
                assert (response.status_code, response.content) == not_found, (someone.email, method, path + end)
        for department_id in (it.id, uuid.uuid4()):
            for method, body in (("GET", None), ("POST", {"name": NAME, "icon": ICON})):
                response = ask(method, f"departments/{department_id}/request-types/", body)
                assert refusal(response) == (403, "forbidden")
    assert (RequestType.objects.values().get(), AuditEntry.objects.count()) == before
    assert call("GET", f"request-types/{uuid.uuid4()}/").content == not_found[1]
