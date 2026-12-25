# SPDX-License-Identifier: AGPL-3.0-only

"""A request that one person sends for another one."""

import pytest

from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, departments
from projectzero.req.models import Request
from projectzero.tests.desk import (  # noqa: F401
    NAME,
    answers,
    asked,
    both,
    caller,
    desk,
    person,
    publish,
    question,
    refusal,
    set_people,
    staff,
    step,
    with_steps,
)
from plane.db.models import Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("portal")]

UNKNOWN = "11111111-1111-4111-8111-111111111111"


def begin(user, type, requester=None, **more):
    body = {"type": str(type.id), "title": "A laptop", "answers": answers(type), **more}
    return caller(user)("POST", "requests/", body | ({"requester": str(requester.id)} if requester else {}))


def sent_for(user, type, requester):
    made = begin(user, type, requester)
    assert made.status_code == 201, made.content
    done = caller(user)("POST", f"requests/{made.json()['id']}/submit/")
    assert done.status_code == 200, done.content
    return Request.objects.system("test").get(pk=made.json()["id"])


def names(rows):
    return [row["id"] for row in rows]


class TestWhoMay:
    def test_an_ordinary_person_cannot(self, desk, staff):  # noqa: F811
        """And learns nothing from the answer: it is the one for a type that does not exist."""
        missing = caller(desk.sara)("GET", f"portal/types/{UNKNOWN}/")
        for response in (
            begin(desk.sara, desk.laptop, staff["Huda"]),
            caller(desk.sara)("GET", f"portal/types/{desk.laptop.id}/?for={staff['Huda'].id}"),
        ):
            assert (response.status_code, response.json()) == (missing.status_code, missing.json())
        [group] = caller(desk.sara)("GET", "portal/types/").json()["results"]
        assert [(row["for_you"], row["for_others"]) for row in group["types"]] == [(True, False)]

    def test_a_resolver_can_also_where_they_may_not_ask_themselves(self, desk):  # noqa: F811
        quiet = publish(desk.mona, desk.it, both("Only by phone"), requesters=(), resolvers=[person(desk.omar)])
        [group] = caller(desk.omar)("GET", "portal/types/").json()["results"]
        assert {row["name"]["en"]: (row["for_you"], row["for_others"]) for row in group["types"]} == {
            "Only by phone": (False, True),
            NAME["en"]: (True, True),
        }
        assert caller(desk.sara)("GET", f"portal/types/{quiet.id}/").status_code == 404
        assert caller(desk.omar)("GET", f"portal/types/{quiet.id}/").status_code == 200
        assert begin(desk.omar, quiet).status_code == 404
        assert begin(desk.omar, quiet, desk.sara).status_code == 201

    def test_a_person_who_does_not_exist_or_has_left(self, desk, staff):  # noqa: F811
        staff["Huda"].is_active = False
        staff["Huda"].save()
        for id in (UNKNOWN, staff["Huda"].id, "nobody"):
            assert caller(desk.omar)("GET", f"portal/types/{desk.laptop.id}/?for={id}").status_code == 404
        assert begin(desk.omar, desk.laptop, staff["Huda"]).status_code == 422


def test_nobody_hears_of_it_before_it_is_sent(desk):  # noqa: F811
    draft = begin(desk.omar, desk.laptop, desk.sara).json()
    for_sara = caller(desk.sara)
    for ref in (draft["id"], draft["number"]):
        assert for_sara("GET", f"requests/{ref}/").json() == for_sara("GET", f"requests/{UNKNOWN}/").json()
    assert for_sara("GET", "me/requests/").json()["results"] == []
    assert not Notification.objects.filter(receiver=desk.sara).exists()

    shown = caller(desk.omar)("GET", f"requests/{draft['id']}/").json()["pz"]
    assert shown["requester"]["display_name"] == "Sara"
    caller(desk.omar)("POST", f"requests/{draft['id']}/cancel/")
    assert for_sara("GET", f"requests/{draft['id']}/").status_code == 404
    assert not Notification.objects.filter(receiver=desk.sara).exists()


@pytest.mark.feature("notifications")
def test_both_read_it_and_both_names_are_on_it(desk):  # noqa: F811
    request = sent_for(desk.omar, desk.laptop, desk.sara)
    for user in (desk.sara, desk.omar):
        shown = caller(user)("GET", f"requests/{request.pk}/").json()["pz"]
        assert (shown["requester"]["display_name"], shown["submitted_by"]["display_name"]) == ("Sara", "Omar")
        assert "cancel" in shown["actions"]
        assert names(caller(user)("GET", "me/requests/").json()["results"]) == [str(request.pk)]
        [sent] = [
            line for line in caller(user)("GET", f"requests/{request.pk}/activity/").json()["results"] if "for" in line
        ]
        assert (sent["by"]["display_name"], sent["for"]["display_name"]) == ("Omar", "Sara")
    [told] = Notification.objects.filter(receiver=desk.sara, data__pz__kind="request.sent_for_you")
    assert "Omar" in str(told.data) and "A laptop" not in str(told.data) + told.title
    assert not Notification.objects.filter(receiver=desk.omar, data__pz__kind="request.sent_for_you").exists()
    [entry] = AuditEntry.objects.filter(action="request.submitted")
    assert (entry.actor_id, entry.after["requester_id"]) == (desk.omar.id, str(desk.sara.id))


@pytest.mark.feature("approvals")
def test_neither_approves_it(desk, staff):  # noqa: F811
    everyone = [person(user) for user in (desk.sara, desk.omar, staff["Huda"])]
    type = publish(desk.mona, desk.it, form=with_steps(step("budget", *everyone)), resolvers=[person(desk.omar)])
    request = sent_for(desk.omar, type, desk.sara)
    [stop] = [
        stop
        for stop in caller(desk.sara)("GET", f"requests/{request.pk}/").json()["pz"]["route"]
        if stop["kind"] == "step"
    ]
    # Lina manages Sara and decides in the place of Sara.
    assert [one["display_name"] for one in stop["approvers"]] == ["Huda", "Lina"]
    assert asked(staff["Huda"], request).state == "waiting"


class TestWhomItIsFor:
    def test_can_be_changed_in_a_draft(self, desk, staff):  # noqa: F811
        id = begin(desk.omar, desk.laptop, desk.sara).json()["id"]
        changed = caller(desk.omar)("PATCH", f"requests/{id}/", {"requester": str(staff["Huda"].id)})
        assert changed.status_code == 200
        assert Request.objects.system("test").get(pk=id).requester == staff["Huda"]
        back = caller(desk.omar)("PATCH", f"requests/{id}/", {"requester": str(desk.omar.id)})
        assert back.status_code == 200, "everyone may ask for a laptop"

    def test_not_by_whoever_may_ask_only_for_themselves(self, desk, staff):  # noqa: F811
        id = begin(desk.sara, desk.laptop).json()["id"]
        changed = caller(desk.sara)("PATCH", f"requests/{id}/", {"requester": str(staff["Huda"].id)})
        assert refusal(changed) == (409, "not_for_them")
        assert Request.objects.system("test").get(pk=id).requester == desk.sara

    def test_not_after_it_was_sent(self, desk, staff):  # noqa: F811
        request = sent_for(desk.omar, desk.laptop, desk.sara)
        changed = caller(desk.omar)("PATCH", f"requests/{request.pk}/", {"requester": str(staff["Huda"].id)})
        assert changed.status_code == 409
        assert Request.objects.system("test").get(pk=request.pk).requester == desk.sara

    def test_nor_for_somebody_who_left_meanwhile(self, desk):  # noqa: F811
        id = begin(desk.omar, desk.laptop, desk.sara).json()["id"]
        desk.sara.is_active = False
        desk.sara.save()
        assert refusal(caller(desk.omar)("POST", f"requests/{id}/submit/")) == (409, "requester_left")

    def test_nor_once_one_may_not_do_it_any_more(self, desk):  # noqa: F811
        id = begin(desk.omar, desk.laptop, desk.sara).json()["id"]
        with changes.change(desk.mona, "test") as ch:
            set_people(ch, desk.laptop, resolvers=[])
        assert refusal(caller(desk.omar)("POST", f"requests/{id}/submit/")) == (409, "type_closed")


@pytest.mark.feature("request_types")
def test_the_form_asks_what_it_would_ask_them(desk, staff):  # noqa: F811
    """The question is for people of the department, where Sara is and Omar is not."""
    with changes.change(desk.mona, "test") as ch:
        departments.add_member(ch, desk.it, desk.sara)
    form = with_steps()
    badge = question("text", both("Badge"), key="badge", required=True)
    form["form"]["sections"][0]["questions"] = [
        question("text", both("Model"), key="model"),
        badge | {"only_when": {"@department__in": str(desk.it.id)}},
    ]
    type = publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])

    def asks(query=""):
        shown = caller(desk.omar)("GET", f"portal/types/{type.id}/{query}").json()
        [_, question] = shown["form"]["sections"][0]["questions"]
        return question["only_when"]

    assert asks() == {"or": []}
    assert asks(f"?for={desk.sara.id}") == {"and": []}
    readers = caller(desk.omar)("GET", f"portal/types/{type.id}/?for={desk.sara.id}").json()["readers"]["groups"]
    assert readers[0] == {"kind": "requester", "items": [{"label": "Sara", "count": None, "id": str(desk.sara.id)}]}
