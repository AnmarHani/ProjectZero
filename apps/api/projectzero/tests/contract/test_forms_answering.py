# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (imported pytest fixtures)

"""The page behind the link: what it shows, whom it lets in, and what it takes."""

import json
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.dispatch import receiver
from django.utils import timezone

from projectzero.core import mail
from projectzero.core.job_models import Job
from projectzero.forms import access, answering, events, sharing
from projectzero.forms.form_models import Answer, AnswerFile, Form
from projectzero.tests.contract.test_forms import PNG, lina, omar, sara, upload  # noqa: F401
from projectzero.tests.desk import caller, person, refusal
from projectzero.tests.form_kit import ANSWERS, ITEMS, item, publish, quick_proof, send, settings, solve, visitor  # noqa: F401
from plane.db.models import FileAsset, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("forms")]

OPEN = {"who": "anybody"}


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()


def test_a_visitor_answers(sara):
    form = publish(sara, settings=OPEN)
    ask = visitor()
    page = ask("GET", f"f/{form.key}/")
    assert page["X-Robots-Tag"] == "noindex, nofollow" and page["Cache-Control"] == "no-store"
    shown = page.json()
    assert (shown["state"], shown["keeps"], shown["needs_proof"]) == ("open", "no_name", True)
    assert [question["title"] for question in shown["form"]["items"]] == [question["title"] for question in ITEMS]
    # Nothing about the form but what stands on it.
    assert str(sara.id) not in page.content.decode() and str(form.id) not in page.content.decode()
    assert shown.keys() == {
        "state", "form", "version", "color", "tokens", "keeps", "name", "once", "may_change", "copy_to", "needs_proof"
    }  # fmt: skip

    sent = send(ask, form, proof=True, seconds=40)
    assert sent.status_code == 201
    [answer] = Answer.objects.all()
    assert (answer.values, answer.person, answer.seconds) == (ANSWERS, None, 40)


def test_every_reason_not_to_show_a_form_looks_the_same(sara, omar, lina):
    ask, inside = visitor(), caller(omar)
    unknown = [each("GET", "f/zzzzzzzzzzzzzzzzzzzzzz/").content for each in (ask, inside)]
    hidden = {
        "for people who sign in": publish(sara),
        "for somebody else": publish(sara, settings={"who": "chosen"}, answer=[person(lina)]),
        "closed": publish(sara, settings=OPEN),
        "early": publish(sara, settings=OPEN),
        "late": publish(sara, settings=OPEN),
        "full": publish(sara, settings=OPEN | {"most": 1}),
        "deleted": publish(sara, settings=OPEN),
        "never published": publish(sara, settings=OPEN),
    }
    caller(sara)("PATCH", f"forms/{hidden['closed'].id}/", {"is_open": False})
    settings(hidden["early"], opens_at=(timezone.now() + timedelta(days=1)).isoformat())
    settings(hidden["late"], closes_at=(timezone.now() - timedelta(days=1)).isoformat())
    send(ask, hidden["full"], proof=True)
    caller(sara)("DELETE", f"forms/{hidden['deleted'].id}/")
    Form.objects.filter(id=hidden["never published"].id).update(live=None, state="draft")
    for why, form in hidden.items():
        for each, expected in zip((ask, inside), unknown, strict=True):
            if each is inside and why == "for people who sign in":
                continue
            page = each("GET", f"f/{form.key}/")
            assert (page.status_code, page.content) == (404, expected), why
            assert each("GET", f"f/{form.key}/challenge/").status_code == 404, why
            if why in ("for people who sign in", "for somebody else", "deleted", "never published"):
                assert (
                    each(
                        "POST", f"f/{form.key}/answers/", {"version": 1, "values": ANSWERS, "keeps": "name"}
                    ).status_code
                    == 404
                ), why


def test_a_closed_form_says_only_what_its_owner_wrote(sara):
    form = publish(sara, settings=OPEN | {"closed_text": "See you next year."})
    caller(sara)("PATCH", f"forms/{form.id}/", {"is_open": False})
    assert visitor()("GET", f"f/{form.key}/").json() == {"state": "closed", "text": "See you next year."}
    settings(form, who="signed_in")
    assert visitor()("GET", f"f/{form.key}/").status_code == 404


def test_the_address_cannot_be_guessed(sara):
    keys = {publish(sara).key for _ in range(3)}
    assert len(keys) == 3 and all(len(key) == 22 for key in keys)


def test_a_closed_form_takes_no_answers(sara):
    form, ask = publish(sara, settings=OPEN), visitor()
    proof = solve(ask, form)
    caller(sara)("PATCH", f"forms/{form.id}/", {"is_open": False})
    body = {"version": 1, "values": ANSWERS, "keeps": "no_name", "proof": proof}
    assert refusal(ask("POST", f"f/{form.key}/answers/", body)) == (409, "closed")
    settings(form, most=1)
    caller(sara)("PATCH", f"forms/{form.id}/", {"is_open": True})
    assert send(caller(sara), form).status_code == 201
    assert refusal(send(caller(sara), form)) == (409, "closed")
    assert form.answers.count() == 1


def test_the_sum_counts_once_and_only_for_its_form(sara):
    form, other, ask = publish(sara, settings=OPEN), publish(sara, settings=OPEN), visitor()
    proof = solve(ask, form)
    body = {"version": 1, "values": ANSWERS, "keeps": "no_name", "proof": proof}
    assert refusal(ask("POST", f"f/{other.key}/answers/", body)) == (422, "not_checked")
    # A mistake in an answer does not cost another sum.
    assert ask("POST", f"f/{form.key}/answers/", body | {"values": {"rating": 9}}).status_code == 422
    assert ask("POST", f"f/{form.key}/answers/", body).status_code == 201
    assert refusal(ask("POST", f"f/{form.key}/answers/", body)) == (422, "not_checked")
    for bad in (
        None,
        {},
        proof | {"number": proof["number"] + 1},
        proof | {"number": str(proof["number"])},
        proof | {"signature": "x"},
        proof | {"signature": 7},
        proof | {"salt": "a.b.c"},
        proof | {"salt": proof["salt"].replace(".", ".9", 1)},
    ):
        assert refusal(ask("POST", f"f/{form.key}/answers/", body | {"proof": bad})) == (422, "not_checked"), bad
    assert Answer.objects.count() == 1


def test_an_old_sum_does_not_count(sara, monkeypatch):
    form, ask = publish(sara, settings=OPEN), visitor()
    monkeypatch.setattr("projectzero.forms.proof.SECONDS", -1)
    assert refusal(send(ask, form, proof=True)) == (422, "not_checked")


def test_a_program_that_fills_every_field_is_stopped(sara):
    form = publish(sara, settings=OPEN)
    assert refusal(send(visitor(), form, proof=True, fax="123")) == (422, "not_checked")
    assert not Answer.objects.exists()


def test_one_address_sends_twenty_answers_an_hour(sara):
    form, other, ask = publish(sara, settings=OPEN), publish(sara, settings=OPEN), visitor()
    for _ in range(20):
        assert send(ask, form, proof=True).status_code == 201
    assert refusal(send(ask, form, proof=True)) == (429, "too_many")
    assert send(ask, other, proof=True).status_code == 201
    assert Answer.objects.filter(form=form).count() == 20


def test_what_is_wrong_is_said_for_each_question(sara):
    form = publish(sara, settings=OPEN)
    refused = send(visitor(), form, {"colour": "pink1", "rating": 9}, proof=True)
    assert refusal(refused) == (422, "invalid_answers")
    assert refused.json()["details"]["questions"] == {"name": "required", "colour": "option", "rating": "too_large"}


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        "x",
        {},
        {"version": 1},
        {"version": 1, "values": ANSWERS},
        {"version": "x", "values": {}, "keeps": "name"},
        {"version": 0, "values": {}, "keeps": "name"},
        {"version": 1, "values": [], "keeps": "name"},
        {"version": 1, "values": {}, "seconds": -1, "keeps": "name"},
        {"version": 7, "values": ANSWERS, "keeps": "name"},
        {"version": 1, "values": {}, "keeps": "name"},
        {"version": 1, "values": {"name": {"a": [1]}}, "keeps": "name"},
        {"version": 1, "values": {"name": "\x00"}, "keeps": "name"},
    ],
)
def test_bad_bodies(sara, body):
    form = publish(sara)
    assert caller(sara)("POST", f"f/{form.key}/answers/", body).status_code in (400, 409, 422)
    assert not Answer.objects.exists()


def test_an_answer_to_a_hidden_question_is_dropped(sara):
    rule = {"match": "all", "conditions": [{"question": "coming", "op": "is", "value": True}]}
    form = publish(
        sara, [item("coming", "yes_no"), item("food", "short_text", required=True, show_if=rule)], settings=OPEN
    )
    assert send(visitor(), form, {"coming": False, "food": "Hidden", "more": "x"}, proof=True).status_code == 201
    assert Answer.objects.get().values == {"coming": False}
    refused = send(visitor(), form, {"coming": True}, proof=True)
    assert refused.json()["details"]["questions"] == {"food": "required"}


def test_only_the_people_who_were_chosen(sara, omar, lina):
    form = publish(sara, settings={"who": "chosen"}, answer=[person(omar)])
    assert send(caller(omar), form).status_code == 201
    assert send(caller(lina), form).status_code == 404
    assert send(visitor(), form).status_code == 404
    assert Answer.objects.get().person == omar


def test_one_answer_each(sara, omar, lina):
    form = publish(sara, settings={"once": True})
    ask = caller(omar)
    assert send(ask, form).status_code == 201
    assert refusal(send(ask, form)) == (409, "answered_before")
    page = ask("GET", f"f/{form.key}/").json()
    assert page["state"] == "answered" and "mine" not in page
    assert send(ask, form, method="PUT").status_code == 404
    assert send(caller(lina), form).status_code == 201


def test_an_answer_is_changed(sara, omar, lina):
    form = publish(sara, settings={"change": True})
    ask = caller(omar)
    send(ask, form)
    page = ask("GET", f"f/{form.key}/").json()
    assert (page["state"], page["mine"], page["may_change"]) == ("answered", ANSWERS, True)
    assert send(ask, form, ANSWERS | {"rating": 1}, method="PUT").status_code == 200
    [answer] = Answer.objects.all()
    assert (answer.values["rating"], answer.changed_at is not None) == (1, True)
    # Nobody changes an answer that is not theirs, and nobody learns that there is one.
    assert send(caller(lina), form, method="PUT").status_code == 404
    assert "mine" not in caller(lina)("GET", f"f/{form.key}/").json()


def test_the_last_one_in_a_full_form_may_still_change(sara, omar, lina):
    form = publish(sara, settings={"change": True, "most": 1})
    ask = caller(omar)
    send(ask, form)
    assert ask("GET", f"f/{form.key}/").json()["may_change"] is True
    assert send(ask, form, ANSWERS | {"rating": 2}, method="PUT").status_code == 200
    assert caller(lina)("GET", f"f/{form.key}/").status_code == 404


def test_nothing_is_kept_but_what_the_page_has_said(sara, omar):
    form = publish(sara, settings={"anonymous": True})
    ask = caller(omar)
    promised = ask("GET", f"f/{form.key}/").json()["keeps"]
    assert promised == "nothing"
    caller(sara)("PATCH", f"forms/{form.id}/", {"settings": {"anonymous": False}})
    assert refusal(send(ask, form, keeps=promised)) == (409, "form_changed")
    assert not Answer.objects.exists()
    assert send(ask, form, keeps=ask("GET", f"f/{form.key}/").json()["keeps"]).status_code == 201


def test_a_lock_brings_no_old_version_along(sara):
    form = publish(sara)
    with transaction.atomic():
        found = [sharing.find(form.key, sara, lock=True), access.get_for(sara.id, form.id, lock=True)]
    assert not any({"live", "owner"} & each._state.fields_cache.keys() for each in found)


def test_a_form_that_changed_while_somebody_was_answering(sara, omar):
    form, ask = publish(sara), caller(sara)
    path = f"forms/{form.id}/"
    ask("PATCH", path, {"draft": {"title": "New", "items": ITEMS[:1]}, "revision": 1})
    ask("POST", f"{path}publish/")
    assert send(caller(omar), form).status_code == 201
    assert Answer.objects.get().version.number == 1
    form.refresh_from_db()
    type(form.live).objects.filter(id=form.live_id).update(created_at=timezone.now() - timedelta(days=2))
    assert refusal(send(caller(omar), form)) == (409, "form_changed")


def test_a_quiz(sara, omar):
    items = [item("capital", "choice", right=["blue1"], points=3), item("free", "short_text")]
    form = publish(
        sara, items, settings={"once": True}, quiz="at_once", end={"text": "Bye", "url": "https://example.com/x"}
    )
    ask = caller(omar)
    before = ask("GET", f"f/{form.key}/").content.decode()
    assert '"right"' not in before and "example.com" not in before
    end = send(ask, form, {"capital": "gold1"}).json()
    assert (end["text"], end["url"]) == ("Bye", "https://example.com/x")
    assert (end["result"]["score"], end["result"]["most"]) == (0, 3)
    assert ask("GET", f"f/{form.key}/").json()["result"]["score"] == 0


def test_a_quiz_whose_result_comes_later(sara, omar):
    form = publish(sara, [item("capital", "choice", right=["blue1"])], settings={"once": True}, quiz="later")
    ask = caller(omar)
    assert "result" not in send(ask, form, {"capital": "blue1"}).json()
    page = ask("GET", f"f/{form.key}/")
    assert "result" not in page.json() and '"right"' not in page.content.decode()
    caller(sara)("PATCH", f"forms/{form.id}/", {"is_open": False, "results_shown": True})
    assert ask("GET", f"f/{form.key}/").json()["result"]["score"] == 1
    assert Notification.objects.filter(receiver=omar).count() == 1


@pytest.mark.parametrize("shown", ["at_once", "later"])
def test_whoever_has_seen_the_result_changes_nothing(sara, omar, shown):
    items = [item("capital", "choice", right=["blue1"])]
    form = publish(sara, items, settings={"change": True}, quiz=shown)
    ask = caller(omar)
    assert ask("GET", f"f/{form.key}/").json()["may_change"] is (shown == "later")
    assert send(ask, form, {"capital": "gold1"}).json()["may_change"] is (shown == "later")
    if shown == "later":
        assert send(ask, form, {"capital": "green1"}, method="PUT").status_code == 200
        caller(sara)("PATCH", f"forms/{form.id}/", {"results_shown": True})
    page = ask("GET", f"f/{form.key}/").json()
    assert page["result"]["score"] == 0 and "mine" not in page
    assert refusal(send(ask, form, {"capital": "blue1"}, method="PUT")) == (409, "result_seen")
    assert Answer.objects.get().score == 0


def test_files_without_end(sara, omar, monkeypatch):
    monkeypatch.setattr(answering, "MOST_UNSENT", 2)
    form = publish(sara, [item("photo", "file")])
    sent = [upload(omar, f"f/{form.key}/files/", question="photo").status_code for _ in range(3)]
    assert sent == [201, 201, 409]
    assert upload(sara, f"f/{form.key}/files/", question="photo").status_code == 201


def test_files(sara, omar, lina, django_capture_on_commit_callbacks):
    form = publish(sara, [item("photo", "file", kinds="images", most=2), item("name", "short_text")])
    path = f"f/{form.key}/files/"
    first = upload(omar, path, question="photo")
    assert first.status_code == 201
    assert upload(omar, path, b"<script>", "a.html", "text/html", question="photo").status_code == 422
    assert upload(omar, path, b"<script>", "a.png", "image/png", question="photo").status_code == 422
    assert upload(omar, path, question="name").status_code == 404
    assert upload(None, path, question="photo").status_code == 404

    file = first.json()["id"]
    # A file belongs to whoever sent it.
    assert send(caller(lina), form, {"photo": [file]}).json()["details"]["questions"] == {"photo": "file"}
    assert caller(sara)("GET", f"forms/{form.id}/files/{file}/").status_code == 404
    assert send(caller(omar), form, {"photo": [file]}).status_code == 201
    # And counts for one answer.
    assert send(caller(omar), form, {"photo": [file]}).status_code == 422
    got = caller(sara)("GET", f"forms/{form.id}/files/{file}/")
    assert (got.content, got["Content-Type"]) == (PNG, "application/octet-stream")
    assert got["Content-Disposition"].startswith("attachment")
    assert caller(omar)("GET", f"forms/{form.id}/files/{file}/").status_code == 404

    [stored] = FileAsset.objects.filter(entity_type="PZ_FORM")
    with django_capture_on_commit_callbacks(execute=True):
        assert caller(sara)("DELETE", f"forms/{form.id}/answers/").status_code == 204
    assert not AnswerFile.objects.exists() and not FileAsset.all_objects.filter(id=stored.id).exists()
    with pytest.raises(OSError):
        stored.asset.storage.open(stored.asset.name).read()


def test_a_copy_by_email(sara, omar, monkeypatch):
    form = publish(sara, settings={"copy": True})
    page = caller(omar)("GET", f"f/{form.key}/").json()
    assert page["copy_to"] == "omar@example.com"
    assert send(caller(omar), form, copy=True).json()["copied"] is True
    assert send(caller(omar), form).json()["copied"] is False
    # What was answered waits nowhere but in the answer.
    [job] = Job.objects.filter(kind="core.email")
    assert "Blue" not in json.dumps(job.payload) and "blue1" not in json.dumps(job.payload)
    letters = []
    monkeypatch.setattr(EmailMultiAlternatives, "send", lambda letter: letters.append(letter))  # noqa: PLW0108
    mail._send_now(job.payload)
    assert letters[0].to == ["omar@example.com"]
    assert "Which colour?" in letters[0].body and "Blue" in letters[0].body


def test_a_visitor_gets_no_copy(sara):
    form = publish(sara, settings=OPEN | {"copy": True})
    assert visitor()("GET", f"f/{form.key}/").json()["copy_to"] is None
    assert send(visitor(), form, proof=True, copy=True).json()["copied"] is False


def test_the_event_says_what_a_reader_may_see(sara, omar):
    heard = []

    @receiver(events.answered)
    def listen(sender, answer, **_):
        heard.append(answer)

    named, nameless = publish(sara), publish(sara, settings={"anonymous": True, "once": True})
    send(caller(omar), named)
    send(caller(omar), nameless)
    assert heard[0]["person"] == str(omar.id)
    assert heard[0]["questions"]["colour"] == {
        "title": "Which colour?", "type": "choice", "value": "blue1", "text": "Blue"
    }  # fmt: skip
    assert heard[1]["person"] is None and str(omar.id) not in json.dumps(heard[1])
    assert set(heard[1]) == set(heard[0]) and "sent_at" not in heard[1]


def test_the_owner_hears_of_each_answer(sara, omar):
    form = publish(sara, settings={"notify": "each"})
    send(caller(omar), form)
    send(caller(sara), form)
    assert Notification.objects.filter(receiver=sara).count() == 1
