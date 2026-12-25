# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid
from types import SimpleNamespace

import pytest
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext

from projectzero.core.errors import not_found_response
from projectzero.org import changes, departments
from projectzero.req import queues
from projectzero.req.content import assignee
from projectzero.req.models import Request
from projectzero.req.service import lifecycle
from projectzero.tests.desk import (  # noqa: F401
    as_if,
    both,
    caller,
    desk,
    person,
    publish,
    refusal,
    send,
    set_people,
    write,
)

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("queue")]

LIST = "me/to-resolve/"
FORBIDDEN = (403, "forbidden")
BODIES = {"assign": {"resolver": None}, "priority": {"priority": "high"}, "status": {"status": "waiting_for_requester"}}


@pytest.fixture
def people(desk, make_user):  # noqa: F811
    """One of each kind. Omar and Nour resolve laptops, Huda resolves phones in the same department. Mona manages IT,
    so she resolves both."""
    nour, huda, vera, lina = (
        make_user(f"{name.lower()}@example.com", display_name=name) for name in ("Nour", "Huda", "Vera", "Lina")
    )
    phone = publish(desk.mona, desk.it, name=both("New phone"), resolvers=[person(huda)])
    with changes.change(desk.mona, "test") as ch:
        set_people(ch, desk.laptop, resolvers=[person(desk.omar), person(nour)], viewers=[person(vera)])
        departments.add_member(ch, desk.it, lina)
    return SimpleNamespace(
        omar=desk.omar, nour=nour, huda=huda, mona=desk.mona, sara=desk.sara, vera=vera, lina=lina, phone=phone
    )


def ok(response):
    assert response.status_code == 200, response.content
    return response.json()


def press(user, request, name, body=None):
    return caller(user)("POST", f"requests/{getattr(request, 'pk', request)}/{name}/", body or BODIES.get(name))


def listed(user, query=""):
    return ok(caller(user)("GET", f"{LIST}{query}"))["results"]


def pz(user, request):
    return ok(caller(user)("GET", f"requests/{request.pk}/"))["pz"]


def is_unknown(response):
    return (response.status_code, response.content) == (404, not_found_response(RequestFactory().get("/")).content)


def in_status(desk, request, standard):  # noqa: F811
    return as_if(request, status=queues.status(desk.it.id, standard))


def test_from_open_to_closed(desk):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    row = ok(press(desk.omar, request, "take"))
    print("\ntake:", json.dumps(row, ensure_ascii=False))
    omar, sara = ({"id": str(user.id), "display_name": user.display_name} for user in (desk.omar, desk.sara))
    assert (row["id"], row["assignee_ids"]) == (str(request.pk), [omar["id"]])
    assert row["pz"]["status"] == {"standard": "in_progress", "label": "In progress", "phrase": "In progress"}
    assert row["pz"]["waiting_for"] == [omar]

    row = ok(press(desk.omar, request, "status", {"status": "waiting_for_requester"}))
    assert (row["pz"]["status"]["standard"], row["pz"]["waiting_for"]) == ("waiting_for_requester", [sara])
    row = ok(press(desk.mona, request, "priority", {"priority": "urgent"}))
    assert row["priority"] == "urgent"
    row = ok(press(desk.omar, request, "resolve"))
    assert (row["pz"]["status"]["standard"], row["pz"]["waiting_for"]) == ("resolved", [sara])
    row = ok(press(desk.sara, request, "reopen"))
    assert (row["pz"]["status"]["standard"], row["pz"]["waiting_for"]) == ("in_progress", [omar])
    ok(press(desk.omar, request, "resolve"))
    assert ok(press(desk.sara, request, "confirm"))["pz"]["status"]["standard"] == "closed"
    assert refusal(press(desk.sara, request, "reopen")) == (409, "not_resolved")


def test_a_refusal_says_why(desk, people):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    ok(press(desk.omar, request, "take"))
    response = press(people.nour, request, "take")
    print("\ntaken:", response.content.decode())
    assert (refusal(response), response.json()["details"]) == ((409, "already_taken"), {"by": "Omar"})
    assert response.json()["message"] == "Omar already has this request."
    people.nour.profile.language = "ar"
    people.nour.profile.save()
    assert press(people.nour, request, "take").json()["message"] == "هذا الطلب لدى Omar الآن."

    assert refusal(press(desk.mona, request, "assign", {"resolver": str(desk.sara.id)})) == (409, "not_a_resolver")
    assert refusal(press(desk.omar, request, "status", {"status": "closed"})) == (409, "not_a_working_status")
    ok(press(desk.omar, request, "resolve"))
    assert refusal(press(people.nour, request, "take")) == (409, "not_open")


@pytest.mark.parametrize(
    "name, body",
    [
        ("assign", {}),
        ("assign", {"resolver": "omar"}),
        ("priority", {}),
        ("priority", {"priority": "highest"}),
        ("priority", {"priority": None}),
        ("status", {}),
        ("status", {"status": "done"}),
        ("status", ["open"]),
    ],
)
def test_what_is_not_understood(desk, name, body):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    response = caller(desk.mona)("POST", f"requests/{request.pk}/{name}/", body)
    assert refusal(response) == (422, "invalid")


@pytest.mark.feature("access")
def test_who_may_do_what(desk, people):  # noqa: F811
    """Each command by each kind of person, when the request is ready for it. Being its requester gives no right to
    work on it, and reading it gives none at all."""
    resolvers, rest = {"omar", "nour", "mona"}, {"sara", "vera"}
    closed = {"huda", "lina"}

    def outcomes(name, standard, has_it):
        found = {}
        for who in (*sorted(resolvers | rest), *sorted(closed)):
            request = in_status(desk, send(desk.sara, desk.laptop), standard)
            assignee.set(request, has_it, None)
            response = press(getattr(people, who), request, name)
            if who in closed:
                assert is_unknown(response), (who, name)
            elif response.status_code == 200:
                found.setdefault("ok", set()).add(who)
            else:
                found.setdefault(response.json()["code"], set()).add(who)
        return found

    everybody = resolvers | rest
    assert outcomes("take", "open", None) == {"ok": resolvers, "forbidden": rest}
    assert outcomes("release", "in_progress", desk.omar) == {"ok": {"omar"}, "not_yours": everybody - {"omar"}}
    for name in ("assign", "priority"):
        assert outcomes(name, "in_progress", desk.omar) == {"ok": {"mona"}, "forbidden": everybody - {"mona"}}
    for name in ("status", "resolve"):
        may = {"omar", "mona"}
        assert outcomes(name, "in_progress", desk.omar) == {"ok": may, "forbidden": everybody - may}
    for name in ("confirm", "reopen"):
        assert outcomes(name, "resolved", desk.omar) == {"ok": {"sara"}, "forbidden": everybody - {"sara"}}


@pytest.mark.feature("access")
def test_what_is_closed_is_unknown(desk, people):  # noqa: F811
    """Also when nothing is right with the body, and the same as for no request at all."""
    sent, writing = send(desk.sara, desk.laptop), write(desk.sara, desk.laptop)
    waits = as_if(
        send(desk.sara, desk.laptop), status=queues.status(desk.it.id, "waiting_for_approval"), opened_at=None
    )
    names = ("take", "release", "assign", "priority", "status", "resolve", "confirm", "reopen")
    for name in names:
        for body in (None, {"status": "x", "priority": "x", "resolver": "x"}):
            for user, request in (
                (people.huda, sent),
                (people.lina, sent),
                (people.lina, uuid.uuid4()),
                (desk.sara, uuid.uuid4()),
                (desk.omar, writing),
                (desk.mona, writing),
                (desk.omar, waits),
            ):
                assert is_unknown(press(user, request, name, body)), (user.email, name)
    assert Request.objects.system("test").get(pk=sent.pk).status.standard == "open"


@pytest.mark.feature("queue")
class TestToResolve:
    def test_is_theirs_and_what_nobody_has(self, desk, people):  # noqa: F811
        """Theirs first, the oldest first. Nothing that somebody else has, that waits for approval or that is over."""
        first, second, third, fourth, nours = (send(desk.sara, desk.laptop, f"{n}") for n in range(5))
        send(desk.sara, people.phone)
        write(desk.sara, desk.laptop)
        for request in (fourth, third):
            lifecycle.take(desk.omar, request.pk)
        lifecycle.transition(desk.omar, fourth.pk, "waiting_for_requester")
        lifecycle.take(people.nour, nours.pk)
        for standard in ("waiting_for_approval", "changes_requested", "resolved", "closed", "rejected", "cancelled"):
            request = in_status(desk, send(desk.sara, desk.laptop, standard), standard)
            assignee.set(request, desk.omar if standard in ("resolved", "closed", "cancelled") else None, None)

        found = listed(desk.omar)
        print("\nto resolve:", json.dumps(found[:1], ensure_ascii=False))
        assert [(row["name"], row["pz"]["group"], row["pz"]["can_take"]) for row in found] == [
            ("2", "mine", False),
            ("3", "mine", False),
            ("0", "unassigned", True),
            ("1", "unassigned", True),
        ]
        assert [row["id"] for row in found] == [str(each.pk) for each in (third, fourth, first, second)]
        assert [row["name"] for row in listed(people.huda)] == ["For the new colleague"]
        assert [row["name"] for row in listed(desk.mona)] == ["0", "1", "For the new colleague"], "she manages IT"
        for user in (desk.sara, people.vera, people.lina):
            assert listed(user) == [], user.email

    def test_comes_in_pages_at_the_same_cost(self, desk, django_assert_num_queries):  # noqa: F811
        call = caller(desk.omar)
        lifecycle.take(desk.omar, send(desk.sara, desk.laptop).pk)
        listed(desk.omar)
        with CaptureQueriesContext(connection) as few:
            ok(call("GET", LIST))
        for _ in range(3):
            send(desk.sara, desk.laptop)
        lifecycle.take(desk.omar, send(desk.sara, desk.laptop).pk)
        with django_assert_num_queries(len(few)):
            everything = ok(call("GET", LIST))["results"]
        page = ok(call("GET", f"{LIST}?per_page=3"))
        rest = ok(call("GET", f"{LIST}?per_page=3&cursor={page['next_cursor']}"))
        assert [row["id"] for row in page["results"] + rest["results"]] == [row["id"] for row in everything]
        assert (len(everything), rest["next_cursor"]) == (5, None)

    def test_own_request(self, desk):  # noqa: F811
        """A resolver asked for something too. They may take it like any other."""
        send(desk.omar, desk.laptop)
        [row] = listed(desk.omar)
        assert (row["pz"]["group"], row["pz"]["can_take"]) == ("unassigned", True)

    def test_after_leaving_the_list(self, desk, people):  # noqa: F811
        """Also if they may still read the request."""
        request = send(desk.sara, desk.laptop)
        lifecycle.take(desk.omar, request.pk)
        with changes.change(desk.mona, "test") as ch:
            set_people(ch, desk.laptop, resolvers=[person(people.nour)], viewers=[person(desk.omar)])
        assert listed(desk.omar) == []
        assert not {"release", "resolve", "set_status"} & set(pz(desk.omar, request)["actions"])

    @pytest.mark.feature("personal_tasks")
    def test_tab(self, desk, people):  # noqa: F811
        def tab(user):
            answer = ok(caller(user)("GET", "me/work-tabs/"))
            counts = {each["key"]: each["count"] for each in answer["tabs"]}
            return counts.get("to-resolve"), answer["sidebar_count"]

        assert tab(desk.omar) == (0, 0)
        one, _ = send(desk.sara, desk.laptop), send(desk.sara, desk.laptop)
        assert tab(desk.omar) == tab(people.nour) == (2, 2)
        lifecycle.take(desk.omar, one.pk)
        assert (tab(desk.omar), tab(people.nour), tab(people.huda), tab(desk.mona)) == ((2, 2), (1, 1), (0, 0), (1, 1))
        for user in (desk.sara, people.vera, people.lina):
            assert tab(user) == (None, 0), user.email
        lifecycle.resolve(desk.omar, one.pk)
        assert (tab(desk.omar), tab(desk.sara)) == ((1, 1), (None, 1)), "now it waits for her"


class TestDetail:
    def test_actions(self, desk, people):  # noqa: F811
        request = send(desk.sara, desk.laptop)

        def actions():
            """Without those for comments, files, sharing and tasks."""
            found = {name: pz(getattr(people, name), request)["actions"] for name in "omar nour mona sara vera".split()}
            talk = {"comment", "private_note", "add_file", "share", "link_tasks"}
            return {name: [key for key in keys if key not in talk] for name, keys in found.items()}

        manager = ["assign", "give_to_team", "resolve", "set_priority", "set_status"]
        nobody = dict.fromkeys(("omar", "nour", "mona", "sara", "vera"), [])
        free = nobody | {"omar": ["take"], "nour": ["take"], "mona": [*manager, "take"], "sara": ["cancel"]}
        assert actions() == free
        lifecycle.take(desk.omar, request.pk)
        assert actions() == nobody | {
            "omar": ["leave", "release", "resolve", "set_status"],
            "nour": ["join"],
            "mona": sorted([*manager, "join"]),
            "sara": ["cancel"],
        }
        lifecycle.resolve(desk.omar, request.pk)
        answer = ["confirm", "rate", "reopen"]
        assert actions() == nobody | {"omar": ["set_status"], "mona": ["set_status"], "sara": answer}
        for standard in ("waiting_for_approval", "changes_requested", "closed", "rejected", "cancelled"):
            in_status(desk, request, standard)
            offered = {key for found in actions().values() for key in found}
            assert offered <= {"cancel", "edit", "submit", "resubmit", "ask_again"}, standard

    def test_what_the_lists_offer(self, desk, people):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        assert pz(desk.sara, request)["assignable"] == pz(desk.omar, request)["assignable"] == []
        assert pz(desk.sara, request)["statuses"] == pz(desk.omar, request)["statuses"] == []
        shown = pz(desk.mona, request)
        print("\nlists:", json.dumps({key: shown[key] for key in ("assignable", "statuses")}))
        assert [each["display_name"] for each in shown["assignable"]] == ["Mona", "Nour", "Omar"]
        lifecycle.take(desk.omar, request.pk)
        offered = [{key: one[key] for key in ("standard", "label")} for one in pz(desk.omar, request)["statuses"]]
        assert offered == [
            {"standard": "open", "label": "Open"},
            {"standard": "in_progress", "label": "In progress"},
            {"standard": "waiting_for_requester", "label": "Waiting for requester"},
            {"standard": "resolved", "label": "Resolved"},
        ]
        in_status(desk, request, "waiting_for_approval")
        assert pz(desk.mona, request)["statuses"] == []
