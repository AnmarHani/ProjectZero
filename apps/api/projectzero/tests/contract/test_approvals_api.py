# SPDX-License-Identifier: AGPL-3.0-only

"""Deciding, sending again and the list of what waits, as the web asks for them."""

import json
import uuid

import pytest
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext

from projectzero.core.errors import not_found_response
from projectzero.org import changes
from projectzero.req import types
from projectzero.req.models import Assignment
from projectzero.tests.desk import (  # noqa: F401
    NO_STEP_TARGET,
    answers,
    as_if,
    ask_approval,
    asked,
    caller,
    desk,
    person,
    refusal,
    send,
    staff,
    step,
    with_steps,
)
from plane.db.models import User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("notifications")]


def ok(response):
    assert response.status_code == 200, response.content
    return response.json()


def listed(user, query=""):
    return ok(caller(user)("GET", f"me/approvals/{query}"))["results"]


def tab(user):
    """The tab "Approvals" of the person, or None."""
    tabs = ok(caller(user)("GET", "me/work-tabs/"))
    found = next((each for each in tabs["tabs"] if each["key"] == "approvals"), None)
    assert not found or found["count"] <= tabs["sidebar_count"]
    return found and found["count"]


def named(user):
    return {"id": str(user.id), "display_name": user.display_name}


def press(user, request, decision="approve", comment="", number=1):
    address = f"approvals/{asked(user, request, number).id}/decide/"
    return caller(user)("POST", address, {"decision": decision, "comment": comment})


@pytest.fixture
def two_steps(desk, staff):  # noqa: F811
    """Huda and Adam, then Lina."""
    first = step("IT budget", person(staff["Huda"]), person(staff["Adam"]))
    return ask_approval(desk, first, step("security", person(staff["Lina"])))


def test_from_the_list_to_open(desk, staff, two_steps):  # noqa: F811
    huda, adam, lina = (staff[name] for name in ("Huda", "Adam", "Lina"))
    second = ask_approval(desk, step("IT budget", person(huda)))
    page = ok(caller(huda)("GET", "me/approvals/"))
    print("\nwaiting:", json.dumps(page, ensure_ascii=False))
    assert page["next_cursor"] is None
    assert [row["id"] for row in page["results"]] == [str(two_steps.pk), str(second.pk)], "the oldest first"
    [row, other] = page["results"]
    assert row["pz"]["requester"] == named(desk.sara)
    waiting = row["pz"].pop("assignment")
    assert waiting.pop("waiting_since")
    assert waiting == {
        "as": "approver",
        "id": str(asked(huda, two_steps).id),
        "step": {**NO_STEP_TARGET, "number": 1, "of": 2, "name": "IT budget"},
        "for": None,
    }
    [in_the_list_of_sara] = [each for each in mine(desk.sara) if each["id"] == row["id"]]
    assert row == in_the_list_of_sara, "besides that it is the same row"

    shown = ok(caller(huda)("GET", f"requests/{two_steps.pk}/"))["pz"]
    assert shown["actions"] == ["add_file", "comment", "decide"]
    mine_now = {"as": "approver", "id": waiting["id"], "step_number": 1, "step_name": "IT budget", "for": None}
    assert shown["my_assignment"] == mine_now

    decided = ok(press(huda, two_steps, comment="Within the budget."))
    print("\ndecide:", json.dumps(decided, ensure_ascii=False))
    assert decided["recorded"].pop("at")
    assert decided["recorded"] == {"decision": "approve"}
    assert decided["next_assignment_id"] == other["pz"]["assignment"]["id"]
    assert decided["request"]["id"] == row["id"]
    assert decided["request"]["pz"]["waiting_for"] == [named(adam)]

    shown = ok(caller(huda)("GET", f"requests/{two_steps.pk}/"))["pz"]
    assert (shown["actions"], shown["my_assignment"]) == (["add_file", "comment"], None), "they can still read it"
    [stop] = [stop for stop in shown["route"] if stop["state"] == "current"]
    print("\nstop:", json.dumps(stop, ensure_ascii=False))
    [made] = stop["decisions"]
    assert made.pop("at")
    said = {"decision": "approve", "comment": "Within the budget."}
    assert made == {"by": named(huda), "for": None, **said}
    assert stop["progress"] == {"approved": 1, "of": 2}
    assert {each["display_name"]: each["state"] for each in stop["approvers"]} == {
        "Adam": "waiting",
        "Huda": "decided",
    }

    ok(press(adam, two_steps))
    done = ok(press(lina, two_steps, number=2))
    assert done["next_assignment_id"] is None
    assert done["request"]["pz"]["status"] == {"standard": "open", "label": "Open", "phrase": "Open"}
    route = ok(caller(desk.sara)("GET", f"requests/{two_steps.pk}/"))["pz"]["route"]
    assert [stop["state"] for stop in route] == ["finished", "finished", "finished", "current", "not_started"]
    assert [len(stop["decisions"]) for stop in route[1:3]] == [2, 1]


def mine(user):
    return ok(caller(user)("GET", "me/requests/"))["results"]


def test_what_one_has_decided(desk, staff, two_steps):  # noqa: F811
    """The newest first, also after it was sent again and after others decided."""
    huda = staff["Huda"]
    second = ask_approval(desk, step("IT budget", person(huda)))
    ok(press(huda, second))
    ok(press(huda, two_steps, "send_back", "Which model?"))
    ok(caller(desk.sara)("POST", f"requests/{two_steps.pk}/resubmit/"))
    rows = listed(huda, "?decided=1")
    print("\ndecided:", json.dumps(rows[0]["pz"]["assignment"], ensure_ascii=False))
    assert [row["id"] for row in rows] == [str(two_steps.pk), str(second.pk)]
    given = rows[0]["pz"]["assignment"]
    assert given["step"] == {**NO_STEP_TARGET, "number": 1, "of": 2, "name": "IT budget"}
    assert given["decision"].pop("at")
    assert given["decision"] == {"decision": "send_back", "comment": "Which model?"}
    assert [row["id"] for row in listed(huda)] == [str(two_steps.pk)], "it waits for her again"
    assert given["id"] != listed(huda)[0]["pz"]["assignment"]["id"]
    assert listed(staff["Adam"], "?decided=1") == [], "he did not decide"
    assert [row["pz"]["assignment"]["decision"]["decision"] for row in listed(huda, "?decided=1&cursor=1")] == [
        "approve"
    ]


@pytest.mark.feature("approvals")
def test_sent_back_and_sent_again(desk, staff, two_steps):  # noqa: F811
    """With the questions and the steps of the version it was sent with, though there is a newer one."""
    changed = {"answers": answers(two_steps.type, text="T16")}
    with changes.change(desk.mona, "test") as ch:
        types.save_draft(ch, two_steps.type, with_steps(step("new", person(desk.omar))))
        types.publish(ch, two_steps.type)
    call, address = caller(desk.sara), f"requests/{two_steps.pk}/"
    ok(press(staff["Huda"], two_steps, "send_back", "Which model?"))
    shown = ok(call("GET", address))["pz"]
    assert shown["actions"] == ["add_file", "cancel", "comment", "edit", "resubmit", "share"]
    assert (shown["group"], shown["type_version"]) == ("needs_you", 1)
    assert shown["form"]["sections"][0]["questions"][0]["field_id"] in changed["answers"]
    stop = shown["route"][1]
    assert (stop["state"], stop["decisions"][0]["comment"]) == ("sent_back", "Which model?")
    assert ok(caller(staff["Huda"])("GET", address))["pz"]["actions"] == ["add_file", "comment"]

    ok(call("PATCH", address, changed))
    key = {"Idempotency-Key": "again-1"}
    sent = ok(call("POST", f"{address}resubmit/", **key))
    print("\nresubmit:", json.dumps(sent, ensure_ascii=False))
    assert sent["status"]["standard"] == "waiting_for_approval"
    assert sent["next"] == {"kind": "approval", "step": 1, "waiting_for": [named(staff["Adam"]), named(staff["Huda"])]}
    assert [each["state"] for each in sent["steps"]] == ["current", "not_started"]
    assert ok(call("POST", f"{address}resubmit/", **key)) == sent, "pressed twice"
    assert refusal(call("POST", f"{address}resubmit/")) == (409, "not_sent_back")
    assert refusal(call("PATCH", address, changed)) == (409, "not_editable")
    shown = ok(call("GET", address))["pz"]
    assert (shown["cycle"], shown["actions"], shown["form"]) == (2, ["add_file", "cancel", "comment", "share"], None)
    assert shown["answers"][0]["items"][0]["value"] == "T16"


class TestRefusals:
    @pytest.mark.feature("approvals")
    def test_too_late(self, desk, staff, two_steps):  # noqa: F811
        ok(press(staff["Huda"], two_steps, "reject", "Too expensive."))
        response = press(staff["Adam"], two_steps)
        assert refusal(response) == (409, "already_decided")
        details = response.json()["details"]
        assert details.pop("at")
        assert details == {"by": named(staff["Huda"])}

        request = ask_approval(desk, step("one", person(staff["Huda"])))
        ok(caller(desk.sara)("POST", f"requests/{request.pk}/cancel/"))
        assert refusal(press(staff["Huda"], request)) == (409, "no_longer_asked")
        assert listed(staff["Huda"]) == []

    @pytest.mark.parametrize("decision", ["reject", "send_back"])
    def test_without_a_reason(self, staff, two_steps, decision):  # noqa: F811
        assert refusal(press(staff["Huda"], two_steps, decision, "  ")) == (422, "comment_required")
        assert refusal(press(staff["Huda"], two_steps, decision, "x" * 10_001)) == (422, "invalid")

    def test_what_is_no_decision(self, staff, two_steps):  # noqa: F811
        for decision in ("", "approved", None):
            assert refusal(press(staff["Huda"], two_steps, decision)) == (422, "invalid")
        assert refusal(caller(staff["Huda"])("GET", "me/approvals/?decided=maybe")) == (422, "invalid")

    @pytest.mark.feature("approvals")
    def test_their_own(self, desk, staff, two_steps):  # noqa: F811
        as_if(two_steps, requester=staff["Huda"])
        assert refusal(press(staff["Huda"], two_steps)) == (403, "own_request")

    @pytest.mark.feature("access")
    def test_what_is_not_theirs_does_not_exist(self, desk, staff, two_steps):  # noqa: F811
        unknown = not_found_response(RequestFactory().get("/")).content
        theirs, later = asked(staff["Huda"], two_steps).id, asked(staff["Lina"], two_steps, 2).id
        for user, assignment_id in [
            (staff["Adam"], theirs),
            (desk.sara, theirs),
            (desk.mona, theirs),
            (desk.omar, theirs),
            (staff["Lina"], later),
            (staff["Lina"], uuid.uuid4()),
        ]:
            response = caller(user)("POST", f"approvals/{assignment_id}/decide/", {"decision": "approve"})
            assert (response.status_code, response.content) == (404, unknown), user
        response = caller(staff["Lina"])("POST", f"requests/{two_steps.pk}/resubmit/")
        assert (response.status_code, response.content) == (404, unknown)
        assert refusal(caller(staff["Adam"])("POST", f"requests/{two_steps.pk}/resubmit/")) == (409, "not_sent_back")


class TestWhoIsTold:
    def test_the_tab_is_there_once_they_were_asked(self, desk, staff, two_steps):  # noqa: F811
        huda, adam, lina = (staff[name] for name in ("Huda", "Adam", "Lina"))
        assert (tab(huda), tab(adam)) == (1, 1)
        assert (tab(lina), listed(lina)) == (None, []), "her turn has not come"
        assert tab(desk.sara) is tab(desk.mona) is tab(desk.omar) is None
        ok(press(huda, two_steps))
        assert (tab(huda), tab(adam), tab(lina)) == (0, 1, None)
        ok(press(adam, two_steps))
        assert (tab(huda), tab(adam), tab(lina)) == (0, 0, 1)
        assert [row["id"] for row in listed(lina)] == [str(two_steps.pk)]

    def test_a_cancelled_request_leaves_every_list(self, desk, staff, two_steps):  # noqa: F811
        ok(caller(desk.sara)("POST", f"requests/{two_steps.pk}/cancel/"))
        assert (tab(staff["Huda"]), listed(staff["Huda"])) == (0, [])
        assert tab(staff["Lina"]) is None, "she never learns of it"

    def test_nobody_gets_the_rows_of_others(self, desk, staff, two_steps):  # noqa: F811
        """Mona may open every request of the department and Huda decides. Neither list has anything of the other."""
        only_mona = ask_approval(desk, step("one", person(desk.mona)))
        send(desk.sara, desk.laptop)
        theirs = {name: [row["id"] for row in listed(user)] for name, user in (staff | {"Mona": desk.mona}).items()}
        both = [str(two_steps.pk)]
        assert theirs == {"Huda": both, "Adam": both, "Lina": [], "Mona": [str(only_mona.pk)]}
        ok(press(staff["Huda"], two_steps))
        assert [listed(user, "?decided=1") for user in (desk.mona, staff["Adam"], desk.sara)] == [[], [], []]

    def test_whoever_is_deactivated_is_told_nothing(self, staff, two_steps):  # noqa: F811
        ok(press(staff["Huda"], two_steps))
        call, theirs = caller(staff["Huda"]), asked(staff["Huda"], two_steps).id
        User.objects.filter(id=staff["Huda"].id).update(is_active=False)
        assert call("GET", "me/approvals/?decided=1").status_code == 401
        assert call("POST", f"approvals/{theirs}/decide/", {"decision": "approve"}).status_code == 401

    @pytest.mark.parametrize("decision", ["approve", "reject"])
    def test_who_can_read_it_afterwards(self, desk, staff, decision):  # noqa: F811
        """Whoever decided and whoever was asked with them. Not whoever was asked for nothing."""
        steps = (
            step("one", person(staff["Huda"]), person(staff["Adam"]), rule="any"),
            step("two", person(staff["Lina"])),
        )
        request = ask_approval(desk, *steps)
        ok(press(staff["Huda"], request, decision, "Because."))
        seen = {name: caller(user)("GET", f"requests/{request.pk}/").status_code for name, user in staff.items()}
        assert seen == {"Huda": 200, "Adam": 200, "Lina": 200 if decision == "approve" else 404}


def test_the_list_in_arabic(desk, staff):  # noqa: F811
    budget = step("budget", person(staff["Huda"]))
    budget["name"]["ar"] = "الميزانية"
    ask_approval(desk, budget)
    staff["Huda"].profile.language = "ar"
    staff["Huda"].profile.save()
    [row] = listed(staff["Huda"])
    assert row["pz"]["assignment"]["step"]["name"] == "الميزانية"


@pytest.mark.parametrize("query", ["", "?decided=1"])
def test_many_rows_cost_as_much_as_one(desk, staff, query, django_assert_num_queries):  # noqa: F811
    huda = staff["Huda"]

    def one_more():
        request = ask_approval(desk, step("one", person(huda)), step("two", person(staff["Lina"])))
        if query:
            ok(press(huda, request))

    one_more()
    listed(huda, query)
    with CaptureQueriesContext(connection) as one:
        assert len(listed(huda, query)) == 1
    expected = len(one)
    for _ in range(3):
        one_more()
    with django_assert_num_queries(expected):
        assert len(listed(huda, query)) == 4
    assert Assignment.objects.system("test").count() == 8
