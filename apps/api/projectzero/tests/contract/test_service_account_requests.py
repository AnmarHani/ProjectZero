# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811 (imported pytest fixtures)

"""What a service account asks for: it may what its role says, and the responsible person looks after it."""

import pytest

from projectzero.core import jobs
from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, deactivation
from projectzero.org import service_accounts as service
from projectzero.org.models import Grant, Person
from projectzero.req import audience, notices  # noqa: F401
from projectzero.req.models import Assignment, Request
from projectzero.req.service import lifecycle
from projectzero.tests import service_accounts
from projectzero.tests.desk import (  # noqa: F401
    DEPARTMENT_MANAGER, REQUESTERS_MANAGER, again, answers, asked, caller, desk, person, publish, refusal, send, staff,
    step, with_steps, write,
)  # fmt: skip
from projectzero.tests.give import ORG, give
from projectzero.tests.tokens import program, with_secret
from plane.db.models import Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("portal")]


@pytest.fixture
def boss(desk, make_user):
    user = make_user("nadia@example.com", display_name="Nadia")
    give(user, "admin", ORG)
    return user


@pytest.fixture
def shop(desk, boss, staff):
    """Huda is responsible for it, and it may send requests to IT."""
    account = service_accounts.make(staff["Huda"], by=boss)
    give(account, "requester", {"department": desk.it.id})
    return account


def number(request):
    return f"IT-{request.issue.sequence_id}"


def kinds(user):
    return [row.data["pz"]["kind"] for row in Notification.objects.filter(receiver=user).order_by("created_at")]


def test_it_sends_one_and_reads_it(desk, shop):
    call = program(shop, {"requests": "write"})
    made = call("POST", "requests/", {"type": str(desk.laptop.id), "title": "Paper", "answers": answers(desk.laptop)})
    assert made.status_code == 201, made.content
    sent = call("POST", f"requests/{made.json()['id']}/submit/")
    assert sent.status_code == 200, sent.content
    request = Request.objects.system("test").get()
    assert (request.requester, request.submitted_by) == (shop, shop)
    read = call("GET", f"requests/{number(request)}/").json()["pz"]
    assert read["requester"]["display_name"] == "Shop"
    assert [row["id"] for row in call("GET", "me/requests/").json()["results"]] == [str(request.pk)]


def test_only_where_it_has_a_role(desk, boss, staff):
    """Everybody who works here may ask for a laptop, and it is not everybody."""
    other = service_accounts.make(staff["Huda"], "Other", by=boss)
    call = program(other, {"requests": "write"})
    body = {"type": str(desk.laptop.id), "title": "Paper", "answers": answers(desk.laptop)}
    assert call("POST", "requests/", body).status_code == 404


def test_the_responsible_person_looks_after_it(desk, shop, staff, boss):
    huda, call = staff["Huda"], caller(staff["Huda"])
    request = send(shop, desk.laptop)
    shown = call("GET", f"requests/{number(request)}/").json()["pz"]
    assert shown["looked_after_by"] == {"id": str(huda.id), "display_name": "Huda"}
    assert shown["submitted_by"] is None and "cancel" in shown["actions"]
    assert [row["id"] for row in call("GET", "me/requests/").json()["results"]] == [str(request.pk)]
    for other in (desk.sara, boss, staff["Lina"]):
        assert refusal(caller(other)("GET", f"requests/{number(request)}/")) == (404, "not_found")
        assert caller(other)("GET", "me/requests/").json()["results"] == []
    # Everybody who opens it is told that she reads it.
    groups = {
        g["kind"]: g["items"]
        for g in caller(desk.omar)("GET", f"requests/{number(request)}/").json()["pz"]["readers"]["groups"]
    }
    assert [each["label"] for each in groups["keepers"]] == ["Huda"]
    assert [each["label"] for each in groups["requester"]] == ["Shop"]
    assert huda.id in audience.of(request) and shop.id not in audience.of(request)

    lifecycle.take(desk.omar, request.pk)
    lifecycle.transition(desk.omar, request.pk, "waiting_for_requester")
    assert "request.answer_needed" in kinds(huda) and kinds(shop) == []
    answer = call("POST", f"requests/{request.pk}/comments/", {"body": "<p>The blue one</p>", "private": False})
    assert answer.status_code == 201, answer.content
    assert again(request).status.standard == "in_progress"
    lifecycle.resolve(desk.omar, request.pk)
    assert call("POST", f"requests/{request.pk}/confirm/").status_code == 200


def test_without_one_the_admins_do(desk, shop, staff, boss):
    request = send(shop, desk.laptop)
    assert refusal(caller(boss)("GET", f"requests/{number(request)}/")) == (404, "not_found")
    with changes.change(boss) as ch:
        deactivation.deactivate(ch, staff["Huda"])
    jobs.run_due()
    shown = caller(boss)("GET", f"requests/{number(request)}/")
    assert shown.status_code == 200 and shown.json()["pz"]["looked_after_by"] is None
    [notice] = Notification.objects.filter(receiver=boss)
    assert notice.data["pz"]["kind"] == "service_account.without_responsible"
    assert "can now read the requests" in notice.data["pz"]["text"]
    opened = AuditEntry.objects.get(action="service_account.opened")
    assert (opened.target_id, opened.actor_id) == (str(shop.id), None)
    assert opened.after == {"name": "Shop", "responsible_id": str(staff["Huda"].id)}
    assert service.keepers(shop.id) == {boss.id}
    assert send(shop, desk.laptop).status.standard == "open"
    # Also when it is gone, somebody looks after what is left.
    with changes.change(boss) as ch:
        service.delete(ch, shop.id)
    assert caller(boss)("GET", f"requests/{number(request)}/").status_code == 200


def test_a_draft_is_its_own(desk, shop, staff):
    call = program(shop, {"requests": "write"})
    call("POST", "requests/", {"type": str(desk.laptop.id), "title": "Paper", "answers": {}})
    request = Request.objects.system("test").get()
    assert caller(staff["Huda"])("GET", f"requests/{number(request)}/").status_code == 404


def test_nothing_opens_when_nothing_was_sent(desk, shop, staff, boss):
    with changes.change(boss) as ch:
        deactivation.deactivate(ch, staff["Huda"])
    jobs.run_due()
    [notice] = Notification.objects.filter(receiver=boss)
    assert "requests" not in notice.data["pz"]["text"]
    assert not AuditEntry.objects.filter(action="service_account.opened").exists()


def test_whoever_names_somebody_else_says_why(desk, shop, staff, boss):
    call, one = caller(boss), f"service-accounts/{shop.id}/"
    huda, lina = staff["Huda"], staff["Lina"]
    assert call("PATCH", one, {"responsible": str(lina.id)}).status_code == 200, "nothing was sent yet"
    assert kinds(lina) == kinds(huda) == ["service_account.handed_over"]
    send(shop, desk.laptop)
    asked_for = call("PATCH", one, {"responsible": str(huda.id), "name": "Web shop"})
    assert refusal(asked_for) == (422, "reason_required")
    assert asked_for.json()["details"]["grows"] == [{"kind": "looks_after", "id": str(shop.id), "label": "Shop"}]
    assert call("PATCH", one, {"name": "Web shop"}).status_code == 200, "the others need no reason"
    assert call("PATCH", one, {"responsible": str(huda.id), "reason": "Lina moves on"}).status_code == 200
    for reader, words in ((huda, "You can now read"), (lina, "Huda is now responsible")):
        text = Notification.objects.filter(receiver=reader).latest("created_at").data["pz"]["text"]
        assert words in text and "Lina moves on" in text
    assert AuditEntry.objects.filter(action="service_account.changed", reason="Lina moves on").count() == 1
    assert not AuditEntry.objects.filter(action="access.self_granted").exists()


def test_whoever_makes_themselves_responsible_says_why(desk, shop, staff, boss):
    send(shop, desk.laptop)
    call, one = caller(boss), f"service-accounts/{shop.id}/"
    asked_for = call("PATCH", one, {"responsible": str(boss.id)})
    assert refusal(asked_for) == (422, "reason_required")
    assert asked_for.json()["details"]["grows"] == [{"kind": "looks_after", "id": str(shop.id), "label": "Shop"}]
    assert call("PATCH", one, {"responsible": str(boss.id), "reason": "Huda is away"}).status_code == 200
    assert AuditEntry.objects.filter(action="access.self_granted", reason="Huda is away").count() == 1
    assert kinds(staff["Huda"]) == ["service_account.handed_over"] and kinds(boss) == []


def new_token(**changed):
    return {"name": "Backend", "areas": {"requests": "read"}, "places": None, "expires_at": None, **changed}


@pytest.mark.parametrize("has_roles", [True, False])
def test_whoever_gets_to_what_it_sent_by_a_token_says_why(desk, shop, staff, boss, has_roles):
    """No role opens it, so ending the roles of the account first changes nothing."""
    give(boss, "requester", {"department": desk.it.id})
    request = send(shop, desk.laptop)
    call, tokens = caller(boss), f"service-accounts/{shop.id}/tokens/"
    if not has_roles:
        [grant] = Grant.objects.filter(audience__entries__user=shop, revoked_at=None)
        assert call("DELETE", f"grants/{grant.id}/").status_code == 204
    made = call("POST", tokens, new_token(areas={"work": "read"}))
    assert made.status_code == 201, made.content
    one = f"{tokens}{made.json()['id']}/"
    ways = {
        "make": ("POST", tokens, new_token()),
        "change": ("PATCH", one, {"areas": {"requests": "read"}}),
        "rotate": ("POST", f"{one}rotate/", {"old_secret_ends": "now", "expires_at": None}),
    }
    grows = [{"kind": "looks_after", "id": str(shop.id), "label": "Shop"}]
    for way, (method, path, body) in ways.items():
        for reason in ({}, {"reason": "  "}):
            asked_for = call(method, path, body | reason)
            assert refusal(asked_for) == (422, "reason_required"), way
            assert asked_for.json()["details"]["grows"] == grows
        answer = call(method, path, body | {"reason": f"To {way} it"})
        assert answer.status_code in (200, 201), answer.content
        last = Notification.objects.filter(receiver=staff["Huda"]).latest("created_at").data["pz"]
        assert last["kind"] == "service_account.token_made"
        assert "can now read" in last["text"] and f"To {way} it" in last["text"]
        entry = AuditEntry.objects.get(action="access.self_granted", reason=f"To {way} it")
        assert (entry.actor_id, entry.after) == (boss.id, {"grows": [{"kind": "looks_after", "id": str(shop.id)}]})
    read = with_secret(answer.json()["secret"])("GET", "me/requests/").json()["results"]
    assert [row["id"] for row in read] == [str(request.pk)]
    # Neither a new name nor less than before opens anything.
    assert call("PATCH", one, {"name": "Orders"}).status_code == 200
    assert call("PATCH", one, {"areas": {"work": "read"}}).status_code == 200


def test_a_draft_counts_and_whoever_looks_after_it_says_nothing(desk, shop, staff, boss):
    give(boss, "requester", {"department": desk.it.id})
    tokens = f"service-accounts/{shop.id}/tokens/"
    assert caller(boss)("POST", tokens, new_token()).status_code == 201, "it has nothing of its own"
    write(shop, desk.laptop)
    assert refusal(caller(boss)("POST", tokens, new_token())) == (422, "reason_required")
    huda = staff["Huda"]
    give(huda, ["org.service_accounts.manage"], ORG)
    give(huda, "requester", {"department": desk.it.id})
    assert caller(huda)("POST", tokens, new_token()).status_code == 201
    assert not AuditEntry.objects.filter(action="access.self_granted").exists()


def test_who_is_responsible_does_not_decide_about_it(desk, shop, staff, boss):
    """Huda is an approver, and Lina manages her."""
    huda, lina = staff["Huda"], staff["Lina"]
    with changes.automatic():
        Person.objects.filter(user=huda).update(manager=lina)
    type = publish(desk.mona, desk.it, form=with_steps(step("One", REQUESTERS_MANAGER), step("Two", person(huda))))
    request = send(shop, type)
    assert set(Assignment.objects.system("test").filter(request=request).values_list("approver", flat=True)) == {
        lina.id
    }
    decide = f"approvals/{asked(lina, request).pk}/decide/"
    assert caller(lina)("POST", decide, {"decision": "approve"}).status_code == 200


def test_an_admin_who_looks_after_it_may_decide(desk, shop, staff, boss):
    """Otherwise nobody could: without a responsible person the admins do both."""
    with changes.change(boss) as ch:
        deactivation.deactivate(ch, staff["Huda"])
    type = publish(desk.mona, desk.it, form=with_steps(step("One", REQUESTERS_MANAGER), step("Two", person(boss))))
    request = send(shop, type)
    mona = asked(desk.mona, request)
    assert caller(desk.mona)("POST", f"approvals/{mona.pk}/decide/", {"decision": "approve"}).status_code == 200
    second = asked(boss, request, 2)
    assert caller(boss)("POST", f"approvals/{second.pk}/decide/", {"decision": "approve"}).status_code == 200
    assert again(request).status.standard == "open"


def test_its_name_is_known_to_those_who_read_what_it_sent(desk, shop, staff):
    send(shop, desk.laptop)
    seen = {
        name: [row["display_name"] for row in caller(user)("GET", "service-accounts/names/").json()["results"]]
        for name, user in {"Omar": desk.omar, "Huda": staff["Huda"], "Sara": desk.sara}.items()
    }
    assert seen == {"Omar": ["Shop"], "Huda": ["Shop"], "Sara": []}
    assert program(desk.omar)("GET", "service-accounts/names/").json()["results"] == []


def test_a_request_of_a_person_changes_nothing(desk, shop, staff, boss):
    """Huda looks after the account and not after what others ask."""
    request = send(desk.sara, desk.laptop)
    assert service.keepers(desk.sara.id) == set()
    assert refusal(caller(staff["Huda"])("GET", f"requests/{number(request)}/")) == (404, "not_found")
    assert request.asker_id == desk.sara.id
