# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid
from importlib import import_module
from threading import Barrier, Thread

import pytest
from django.db import connection
from django.test import RequestFactory

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Conflict, not_found_response
from projectzero.items import values
from projectzero.org import changes
from projectzero.req import events, queues, service, types
from projectzero.req.models import Request, Status
from projectzero.tests.desk import (  # noqa: F401
    answers,
    as_if,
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
    set_people,
    write,
)
from projectzero.tests.give import EVERYONE
from plane.db.models import Issue, IssueActivity, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("portal")]


@pytest.fixture
def call(desk):  # noqa: F811
    """Sara calls an address."""
    return caller(desk.sara)


def again(request):
    """The request as it is saved now."""
    return Request.objects.system("test").get(pk=request if isinstance(request, (str, uuid.UUID)) else request.pk)


def shown(response, status=200):
    assert response.status_code == status, response.content
    return response.json()


@pytest.mark.feature("portal")
def test_from_draft_to_cancelled(call, desk):  # noqa: F811
    new = {"type": str(desk.laptop.id), "title": " Laptop for Lina ", "answers": answers(desk.laptop, number="1850")}
    made = shown(call("POST", "requests/", new), 201)
    print("\ncreate:", json.dumps(made, ensure_ascii=False))
    address = f"requests/{made['id']}/"
    assert made == {"id": made["id"], "number": "IT-1", "status": {"standard": "draft", "label": "Draft"}}

    ids = field_ids(desk.laptop)
    saved = shown(call("PATCH", address, {"answers": {ids["number"]: "", ids["date"]: "2027-01-31"}}))
    print("save:", json.dumps(saved, ensure_ascii=False))
    assert saved == made
    request = again(made["id"])
    assert request.issue.name == "Laptop for Lina"
    assert values.read([request.pk])[request.pk] == answers(desk.laptop, date="2027-01-31")

    sent = shown(call("POST", f"{address}submit/", **{"Idempotency-Key": "k1"}))
    print("send:", json.dumps(sent, ensure_ascii=False))
    assert sent == {
        "id": made["id"],
        "number": "IT-1",
        "status": {"standard": "open", "label": "Open"},
        "steps": [],
        "next": {"kind": "queue", "department": {"en": "IT", "ar": "تقنية المعلومات", "label": "IT"}},
    }

    gone = shown(call("POST", f"{address}cancel/"))
    print("cancel:", json.dumps(gone, ensure_ascii=False))
    assert gone == {**made, "status": {"standard": "cancelled", "label": "Cancelled"}}


def test_in_arabic(call, desk):  # noqa: F811
    desk.sara.profile.language = "ar"
    desk.sara.profile.save()
    sent = shown(call("POST", f"requests/{write(desk.sara, desk.laptop).pk}/submit/"))
    assert (sent["status"]["label"], sent["next"]["department"]["label"]) == ("مفتوح", "تقنية المعلومات")


class TestDraft:
    def test_is_the_work_item_of_plane_too(self, desk):  # noqa: F811
        write(desk.sara, desk.laptop)
        request = write(desk.sara, desk.laptop, title="Second")
        item = Issue.objects.get(id=request.pk)
        assert (item.name, queues.number(item), item.project) == ("Second", "IT-2", desk.it.queue_project)
        assert (item.type, item.created_by) == (desk.laptop.item_type.issue_type, desk.sara)
        assert item.state == queues.status(desk.it.id, "draft").state
        assert (request.requester, request.submitted_by, request.cycle) == (desk.sara, desk.sara, 1)
        assert {request.type_version, request.submitted_at, request.opened_at, request.idempotency_key} == {None}

    def test_may_be_empty(self, call, desk):  # noqa: F811
        made = shown(call("POST", "requests/", {"type": str(desk.laptop.id)}), 201)
        assert again(made["id"]).issue.name == ""
        assert shown(call("PATCH", f"requests/{made['id']}/", {})) == made

    def test_what_is_left_out_stays(self, call, desk):  # noqa: F811
        request = write(desk.sara, desk.laptop, number="1850")
        before = request.issue.updated_at
        shown(call("PATCH", f"requests/{request.pk}/", {"title": "Other"}))
        assert values.read([request.pk])[request.pk] == answers(desk.laptop, number="1850")
        shown(call("PATCH", f"requests/{request.pk}/", {"answers": {field_ids(desk.laptop)["number"]: "5"}}))
        item = again(request).issue
        assert item.name == "Other"
        assert item.updated_at > before

    def test_says_what_is_wrong_and_saves_nothing(self, call, desk):  # noqa: F811
        ids = field_ids(desk.laptop)
        wrong = {ids["number"]: "many", ids["date"]: "soon", ids["text"]: "fine", str(uuid.uuid4()): "ignored"}
        expected = {ids["number"]: "not_a_number", ids["date"]: "not_a_date"}
        response = call("POST", "requests/", {"type": str(desk.laptop.id), "answers": wrong})
        assert (refusal(response), response.json()["details"]) == ((422, "invalid_answers"), {"fields": expected})
        assert not Issue.objects.exists()

        request = write(desk.sara, desk.laptop)
        response = call("PATCH", f"requests/{request.pk}/", {"title": "Other", "answers": wrong})
        assert (refusal(response), response.json()["details"]) == ((422, "invalid_answers"), {"fields": expected})
        assert again(request).issue.name == "For the new colleague"

    @pytest.mark.parametrize(
        "body", [{"title": "x" * 256}, {"title": None}, {"title": "a\x00b"}, {"answers": []}, {"answers": None}]
    )
    def test_what_is_not_understood(self, call, desk, body):  # noqa: F811
        address = f"requests/{write(desk.sara, desk.laptop).pk}/"
        assert refusal(call("PATCH", address, body)) == (422, "invalid")
        assert refusal(call("POST", "requests/", {"type": str(desk.laptop.id), **body})) == (422, "invalid")
        assert refusal(call("POST", "requests/", {"type": "laptop"})) == (422, "invalid")

    @pytest.mark.feature("portal")
    def test_only_of_a_type_one_may_send(self, call, desk):  # noqa: F811
        for_mona = publish(desk.mona, desk.it, requesters=[person(desk.mona)], resolvers=[person(desk.omar)])
        with changes.change(desk.mona, "test") as ch:
            never_published = types.create(ch, desk.it, both("Phone"), {})
            set_people(ch, never_published, requesters=[EVERYONE])
            types.retire(ch, desk.laptop)
        for type_id in (for_mona.id, never_published.id, desk.laptop.id, uuid.uuid4()):
            response = call("POST", "requests/", {"type": str(type_id), "title": "x"})
            assert (response.status_code, response.content) == not_found()
        assert not Issue.objects.exists()


class TestSending:
    def test_asks_for_everything_that_is_missing(self, call, desk):  # noqa: F811
        ids = field_ids(desk.laptop)
        address = f"requests/{write(desk.sara, desk.laptop, title='  ', text='', checkbox=False).pk}/"
        response = call("POST", f"{address}submit/")
        assert refusal(response) == (422, "invalid_answers")
        missing = {"title": "required", ids["text"]: "required", ids["checkbox"]: "required"}
        assert response.json()["details"] == {"fields": missing}
        assert response.json()["message"] == "Some answers need a correction. Each one says what to change."

        shown(call("PATCH", address, {"answers": answers(desk.laptop)}))
        assert call("POST", f"{address}submit/").json()["details"] == {"fields": {"title": "required"}}
        shown(call("PATCH", address, {"title": "Laptop"}))
        shown(call("POST", f"{address}submit/"))

    @pytest.mark.feature("request_types")
    def test_goes_by_the_form_that_is_published_now(self, desk):  # noqa: F811
        """The draft was written with the first version."""
        ids = field_ids(desk.laptop)
        screen = types.questions_of(types.definition(desk.laptop))[4]
        request = write(desk.sara, desk.laptop, dropdown=screen["options"][0]["id"], number="5")
        form = desk.laptop.draft
        model, why, _, needed_by, screen, agrees = form["form"]["sections"][0]["questions"]
        screen = {**screen, "options": screen["options"][1:]}
        form["form"]["sections"][0]["questions"] = [model, {**why, "required": True}, needed_by, screen, agrees]
        with changes.change(desk.mona, "test") as ch:
            types.save_draft(ch, desk.laptop, form)
            types.publish(ch, desk.laptop)

        with pytest.raises(Exception, match="invalid_answers") as refused:
            service.submit(desk.sara, request.pk)
        wrong = {ids["long_text"]: "required", ids["dropdown"]: "unknown_option"}
        assert refused.value.details == {"fields": wrong}
        service.save_draft(desk.sara, request.pk, answers={ids["long_text"]: "It broke", ids["dropdown"]: None})
        sent = service.submit(desk.sara, request.pk)
        assert sent.type_version == desk.laptop.current_version
        assert sent.type_version.number == 2

    @pytest.mark.parametrize("change", ["retired", "not for her"])
    def test_a_type_that_closed_keeps_the_draft(self, call, desk, change):  # noqa: F811
        request = write(desk.sara, desk.laptop)
        with changes.change(desk.mona, "test") as ch:
            if change == "retired":
                types.retire(ch, desk.laptop)
            else:
                set_people(ch, desk.laptop, requesters=[person(desk.mona)])
        response = call("POST", f"requests/{request.pk}/submit/", **{"Idempotency-Key": "k"})
        assert refusal(response) == (409, "type_closed")
        assert response.json()["message"] == ("This request type is no longer open. Your answers are saved as a draft.")
        assert again(request).status.standard == "draft"
        shown(call("PATCH", f"requests/{request.pk}/", {"answers": answers(desk.laptop, number="7")}))

    def test_keeps_what_applied_then(self, desk):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        assert request.opened_at >= request.submitted_at
        assert (request.resolved_at, request.closed_at, request.admins_can_read) == (None, None, False)
        assert request.type_version == desk.laptop.current_version


class TestOnce:
    def test_one_key_sends_one_request(self, call, desk):  # noqa: F811
        one, two = (write(desk.sara, desk.laptop).pk for _ in range(2))
        key = {"Idempotency-Key": "press-1"}
        first = shown(call("POST", f"requests/{one}/submit/", **key))
        assert shown(call("POST", f"requests/{one}/submit/", **key)) == first
        assert shown(call("POST", f"requests/{two}/submit/", **key)) == first, "the browser had saved it twice"
        assert again(two).status.standard == "draft"
        for other in ({"Idempotency-Key": "press-2"}, {}):
            assert refusal(call("POST", f"requests/{one}/submit/", **other)) == (409, "already_submitted")
        shown(call("POST", f"requests/{two}/submit/", **{"Idempotency-Key": "press-2"}))
        assert refusal(call("POST", f"requests/{two}/submit/", **{"Idempotency-Key": "x" * 65})) == (422, "invalid")

    def test_the_key_of_somebody_else_is_another_one(self, desk):  # noqa: F811
        sent = [service.submit(user, write(user, desk.laptop).pk, "k") for user in (desk.sara, desk.omar)]
        assert [request.requester for request in sent] == [desk.sara, desk.omar]

    @pytest.mark.django_db(transaction=True)
    def test_pressed_twice_at_once(self, desk):  # noqa: F811
        request = write(desk.sara, desk.laptop)
        outcome = self.two_at_once(desk.sara, [(request.pk, "k"), (request.pk, "k")], held=request)
        assert outcome == [request.pk] * 2
        assert IssueActivity.objects.filter(issue=request.pk).count() == 1
        assert AuditEntry.objects.filter(action="request.submitted").count() == 1

        request = write(desk.sara, desk.laptop)
        outcome = self.two_at_once(desk.sara, [(request.pk, "k1"), (request.pk, "k2")], held=request)
        assert sorted(outcome, key=str) == sorted([request.pk, "already_submitted"], key=str)

    @pytest.mark.django_db(transaction=True)
    def test_two_drafts_with_one_key_at_once(self, desk, monkeypatch):  # noqa: F811
        """Both have looked for the key before either has saved it."""
        submit, barrier = import_module("projectzero.req.service.submit"), Barrier(2, timeout=10)
        check = submit.check_answers
        monkeypatch.setattr(submit, "check_answers", lambda *given: (check(*given), barrier.wait()))
        drafts = [write(desk.sara, desk.laptop).pk for _ in range(2)]
        outcome = self.two_at_once(desk.sara, [(pk, "k") for pk in drafts])
        assert outcome[0] == outcome[1]
        assert sorted(again(pk).status.standard for pk in drafts) == ["draft", "open"]

    def two_at_once(self, user, presses, held=None):
        """Each in a connection of its own. With `held`, both wait for that request first."""
        outcome = []

        def press(request_id, key):
            try:
                outcome.append(service.submit(user, request_id, key).pk)
            except Conflict as error:
                outcome.append(error.code)
            finally:
                connection.close()

        threads = [Thread(target=press, args=args) for args in presses]
        if held:
            with service.locked(held.pk, user.id):
                for thread in threads:
                    thread.start()
                    thread.join(0.5)
                    assert thread.is_alive(), "it did not wait"
        else:
            for thread in threads:
                thread.start()
        for thread in threads:
            thread.join(20)
        assert len(outcome) == 2
        return outcome


class TestAfterwards:
    def test_the_answers_stay_as_they_were_sent(self, call, desk):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        for stage in ("open", "cancelled"):
            for body in ({"title": "Other"}, {"answers": answers(desk.laptop, text="Other")}):
                assert refusal(call("PATCH", f"requests/{request.pk}/", body)) == (409, "not_editable"), stage
            service.cancel(desk.sara, request.pk) if stage == "open" else None
        assert again(request).issue.name == "For the new colleague"
        assert values.read([request.pk])[request.pk] == answers(desk.laptop)

    def test_a_cancelled_draft_is_not_sent(self, call, desk):  # noqa: F811
        request = write(desk.sara, desk.laptop)
        shown(call("POST", f"requests/{request.pk}/cancel/"))
        assert refusal(call("POST", f"requests/{request.pk}/submit/")) == (409, "not_editable")

    @pytest.mark.feature("queue")
    @pytest.mark.parametrize("standard", Status.Standard.values)
    def test_it_is_cancelled_until_it_is_resolved(self, call, desk, standard):  # noqa: F811
        request = as_if(send(desk.sara, desk.laptop), status=queues.status(desk.it.id, standard))
        response = call("POST", f"requests/{request.pk}/cancel/")
        if standard in {"resolved", "closed", "rejected", "cancelled"}:
            assert refusal(response) == (409, "cannot_cancel")
            assert again(request).status.standard == standard
        else:
            assert shown(response)["status"]["standard"] == "cancelled"
            assert again(request).issue.state == queues.status(desk.it.id, "cancelled").state


@pytest.mark.feature("access")
def test_everyone_else(desk, make_user):  # noqa: F811
    """Who may not open it cannot tell it from one that does not exist. Who may, cannot change it."""
    lina = make_user("lina@example.com")
    writing, sent = write(desk.sara, desk.laptop), send(desk.sara, desk.laptop)
    closed = [(user, writing.pk) for user in (lina, desk.omar, desk.mona)] + [(lina, sent.pk), (lina, uuid.uuid4())]
    calls = [
        ("PATCH", "", {"title": "Mine"}, "not_editable"),
        ("POST", "submit/", None, "already_submitted"),
        ("POST", "cancel/", None, "cannot_cancel"),
    ]
    for method, end, body, code in calls:
        for user, request_id in closed:
            response = caller(user)(method, f"requests/{request_id}/{end}", body)
            assert (response.status_code, response.content) == not_found(), (user.email, method, end)
        for user in (desk.omar, desk.mona):
            assert refusal(caller(user)(method, f"requests/{sent.pk}/{end}", body)) == (409, code)
    assert [again(request).status.standard for request in (writing, sent)] == ["draft", "open"]
    assert {again(request).issue.name for request in (writing, sent)} == {"For the new colleague"}


def not_found():
    return 404, not_found_response(RequestFactory().get("/")).content


@pytest.mark.feature("audit")
def test_what_is_recorded(desk):  # noqa: F811
    """Sending and cancelling, without a word of the request. Nothing about a draft."""
    entries = AuditEntry.objects.filter(target_type="request").order_by("id")
    service.cancel(desk.sara, write(desk.sara, desk.laptop, title="Secret").pk)
    assert not entries.exists()
    request = send(desk.sara, desk.laptop, title="Secret", long_text="Secret")
    service.cancel(desk.sara, request.pk)
    about = {"type": str(desk.laptop.id), "version": 1}
    assert [(entry.action, entry.after) for entry in entries] == [
        ("request.submitted", about),
        ("request.cancelled", about),
    ]
    for entry in entries:
        assert (entry.target_id, entry.target_ref, entry.department_id) == (str(request.pk), "IT-2", desk.it.id)
        assert (entry.private, entry.actor_id) == (True, desk.sara.id)
    assert "Secret" not in json.dumps(list(AuditEntry.objects.values()), default=str)

    history = IssueActivity.objects.filter(issue=request.pk).order_by("created_at")
    assert list(history.values_list("field", "old_value", "new_value", "actor")) == [
        ("status", "draft", "open", desk.sara.id),
        ("status", "open", "cancelled", desk.sara.id),
    ]
    assert not Notification.objects.exclude(entity_name="pz").exists()


def test_others_hear_of_it(desk, monkeypatch):  # noqa: F811
    heard = []
    monkeypatch.setattr(events, "_handlers", type(events._handlers)(list))
    for name in ("submitted", "opened", "cancelled"):
        events.on(name)(lambda request, actor, name=name: heard.append((name, request.status.standard, actor)))
    request = send(desk.sara, desk.laptop)
    service.cancel(desk.sara, request.pk)
    assert heard == [
        ("submitted", "draft", desk.sara),
        ("opened", "open", desk.sara),
        ("cancelled", "cancelled", desk.sara),
    ]

    @events.on("cancelled")
    def fails(request, actor):
        raise RuntimeError

    request = send(desk.sara, desk.laptop)
    with pytest.raises(RuntimeError):
        service.cancel(desk.sara, request.pk)
    assert again(request).status.standard == "open", "the change and what follows from it are saved together"
