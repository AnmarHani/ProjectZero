# SPDX-License-Identifier: AGPL-3.0-only

"""After a request is closed, it can be asked for again: a draft with the same answers, linked with the first."""

import pytest

from projectzero.org import changes
from projectzero.req import types
from projectzero.req.models import Request
from projectzero.req.service import create_draft, lifecycle, submit
from projectzero.tests.desk import (  # noqa: F401
    QUESTIONS,
    again,
    answers,
    both,
    caller,
    desk,
    draft,
    field_ids,
    person,
    publish,
    question,
    refusal,
    send,
    staff,
)
from projectzero.tests.give import give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("queue")]

UNKNOWN = "11111111-1111-4111-8111-111111111111"


def closed(desk, type=None, **given):  # noqa: F811
    request = send(desk.sara, type or desk.laptop, title="My laptop", **given)
    lifecycle.take(desk.omar, request.pk)
    lifecycle.resolve(desk.omar, request.pk)
    lifecycle.confirm(desk.sara, request.pk)
    return again(request)


def press(user, request):
    return caller(user)("POST", f"requests/{request.pk}/ask-again/")


def shown(user, id):
    return caller(user)("GET", f"requests/{id}/").json()


def test_a_draft_with_the_same_answers(desk):  # noqa: F811
    first = closed(desk, number="1850")
    assert "ask_again" in shown(desk.sara, first.pk)["pz"]["actions"]
    answer = press(desk.sara, first)
    assert answer.status_code == 201
    made = Request.objects.system("test").get(pk=answer.json()["id"])
    assert (made.status.standard, made.requester, made.reopened_from) == ("draft", desk.sara, first)
    now = shown(desk.sara, made.pk)
    assert now["name"] == "My laptop"
    values = {item["type"]: item["value"] for section in now["pz"]["answers"] for item in section["items"]}
    assert (values["text"], float(values["number"]), values["checkbox"]) == ("T14", 1850, True)
    assert again(first).status.standard == "closed"


def test_pressed_twice_it_is_the_same_draft(desk):  # noqa: F811
    first = closed(desk)
    [one, two] = [press(desk.sara, first).json()["id"] for _ in range(2)]
    assert one == two
    submit(desk.sara, one)
    assert press(desk.sara, first).json()["id"] != one


@pytest.mark.feature("access")
def test_the_link_on_both_is_for_those_who_can_open_the_other(desk, staff):  # noqa: F811
    first = closed(desk)
    made = press(desk.sara, first).json()
    number = {"first": again(first).issue.sequence_id, "made": made["number"]}
    assert shown(desk.sara, first.pk)["pz"]["asked_again"] == [made["number"]]
    assert shown(desk.sara, made["id"])["pz"]["asked_before"] == f"IT-{number['first']}"
    # Nobody else knows of a draft.
    for user in (desk.omar, desk.mona):
        assert shown(user, first.pk)["pz"]["asked_again"] == []
    submit(desk.sara, made["id"])
    assert shown(desk.mona, first.pk)["pz"]["asked_again"] == [made["number"]]
    # Adam resolves only the new one.
    with_adam = publish(desk.mona, desk.it, resolvers=[person(staff["Adam"])])
    Request.objects.system("test").filter(pk=made["id"]).update(type=with_adam)
    seen = shown(staff["Adam"], made["id"])["pz"]
    assert seen["asked_before"] is None and f"IT-{number['first']}" not in str(seen)


def test_what_no_longer_fits_the_form_is_left_out(desk):  # noqa: F811
    first = closed(desk, number="1850")
    ids = field_ids(desk.laptop)
    kept = [{**one, "field_id": ids[one["type"]]} for one in QUESTIONS if one["type"] in ("text", "checkbox")]
    with changes.change(desk.mona, "test") as ch:
        types.save_draft(ch, desk.laptop, draft(*kept, question("long_text", both("What for?"))))
        types.publish(ch, desk.laptop)
    made = press(desk.sara, first).json()["id"]
    items = [item for section in shown(desk.sara, made)["pz"]["answers"] for item in section["items"]]
    assert {item["type"]: item["value"] for item in items} == {"text": "T14", "checkbox": True, "long_text": None}


@pytest.mark.feature("security")
def test_who_and_when(desk, staff):  # noqa: F811
    first = closed(desk)
    missing = caller(staff["Adam"])("POST", f"requests/{UNKNOWN}/ask-again/")
    hidden = press(staff["Adam"], first)
    assert (hidden.status_code, hidden.json()) == (404, missing.json())
    assert refusal(press(desk.mona, first))[0] == 403, "she manages it and did not ask for it"
    assert "ask_again" not in shown(desk.mona, first.pk)["pz"]["actions"]

    still_open = send(desk.sara, desk.laptop)
    assert "ask_again" not in shown(desk.sara, still_open.pk)["pz"]["actions"]
    assert refusal(press(desk.sara, still_open)) == (409, "not_closed")


def test_not_once_the_type_is_gone(desk):  # noqa: F811
    first = closed(desk)
    with changes.change(desk.mona, "test") as ch:
        types.retire(ch, desk.laptop)
    assert "ask_again" not in shown(desk.sara, first.pk)["pz"]["actions"]
    assert refusal(press(desk.sara, first)) == (409, "type_closed")


def test_one_that_was_sent_for_somebody(desk, staff):  # noqa: F811
    """Each of the two asks again for the same person, and only who may send for others does it for them."""
    adam = staff["Adam"]
    give(adam, "resolver", {"type": desk.laptop.id})
    sent = create_draft(adam, desk.laptop.id, "For Sara", answers(desk.laptop), requester=desk.sara)
    submit(adam, sent.pk)
    lifecycle.take(desk.omar, sent.pk)
    lifecycle.resolve(desk.omar, sent.pk)
    lifecycle.confirm(desk.sara, sent.pk)
    by_adam = Request.objects.system("test").get(pk=press(adam, sent).json()["id"])
    assert (by_adam.requester, by_adam.submitted_by) == (desk.sara, adam)
    by_sara = Request.objects.system("test").get(pk=press(desk.sara, sent).json()["id"])
    assert (by_sara.requester, by_sara.submitted_by) == (desk.sara, desk.sara)
