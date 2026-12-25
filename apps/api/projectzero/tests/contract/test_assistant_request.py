# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

"""The assistant prepares a request for review. Sending is a separate checked action."""

import json

import pytest

from projectzero.ai import client
from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes
from projectzero.req import service
from projectzero.req.models import Request, Status
from projectzero.tests.contract.test_assistant_run import confirm, results, states
from projectzero.tests.desk import (
    again,
    both,
    caller,
    desk,  # noqa: F401
    field_ids,
    person,
    publish,
    send,
    set_people,
    step,
    with_steps,
)
from projectzero.tests.office import ask, of, office  # noqa: F401

pytestmark = [
    pytest.mark.contract,
    pytest.mark.django_db,
    pytest.mark.feature("ai_tasks", "assistant"),
]

SENTENCE = "I need a new laptop. Mine is five years old."
ANSWERS = {"title": "Laptop replacement", "answers": {"1": "T14", "2": "Five years old", "3": "1850", "6": "yes"}}


@pytest.fixture
def model(monkeypatch):
    calls, response = [], {"pick": {"type": 1}, "fill": ANSWERS}

    async def stream(messages, *args, **kwargs):
        content = json.loads(messages[-1]["content"])
        calls.append(content)
        yield json.dumps(response["pick"] if "types" in content else response["fill"])

    monkeypatch.setattr(client, "stream", stream)
    return calls, response


def selected(rows):
    return [{"signed": row["signed"], "fields": {}, "anyway": False} for row in rows]


@pytest.mark.parametrize("sentence", ["Please create a request for a new laptop", "أنشئ طلبًا لشراء New laptop"])
def test_create_request_drafts_a_form_without_submitting(ask, desk, model, sentence):
    events = ask(sentence, user=desk.sara)
    assert [(step["kind"], step["checked"]) for step in of("step", events)] == [
        ("request.draft", True),
        ("request.send", False),
    ]


def test_review_uses_only_submittable_type_names_and_question_labels(ask, desk, model):
    calls, _ = model
    publish(desk.mona, desk.it, both("New secret laptop"), requesters=[person(desk.mona)])
    sent = send(desk.sara, desk.laptop, title="EXISTING-BODY-SECRET", long_text="EXISTING-ANSWER-SECRET")
    events = ask(SENTENCE, user=desk.sara)
    [header] = of("plan", events)
    [draft, dispatch] = of("step", events)
    ids = field_ids(desk.laptop)
    assert header["target"] == {"kind": "request", "id": str(desk.laptop.id)}
    assert draft["kind"] == "request.draft" and draft["checked"]
    assert draft["fields"] == {
        "type_id": str(desk.laptop.id),
        "title": "Laptop replacement",
        "answers": {
            ids["text"]: "T14",
            ids["long_text"]: "Five years old",
            ids["number"]: "1850",
            ids["checkbox"]: True,
        },
    }
    portal = caller(desk.sara)("GET", f"portal/types/{desk.laptop.id}/").json()
    assert draft["request_type"] == portal
    assert dispatch["kind"] == "request.send" and dispatch["can_run"] and not dispatch["checked"]
    assert dispatch["after"] == [1] and dispatch["fields"] == {"draft": 1}
    assert len(calls) == 2 and calls[0] == {"sentence": SENTENCE, "types": [{"number": 1, "name": "New laptop"}]}
    assert set(calls[1]) == {"sentence", "questions"}
    assert calls[1]["questions"]["1"] == "Model"
    assert not any(secret in str(calls) for secret in ("SECRET", "As on the list", "Omar", str(desk.laptop.id)))
    assert Request.objects.system("test").count() == 1
    assert again(sent).submitted_at


def test_only_opted_in_send_runs_and_replays_once(ask, desk, model):
    approvals = publish(desk.mona, desk.it, both("New work laptop"), form=with_steps(step("Budget", person(desk.omar))))
    events = ask("I need a new work laptop", user=desk.sara)
    draft, dispatch = selected(of("step", events))
    assert states(confirm(desk.sara, [dispatch])) == [(2, "needs_step", None)]
    assert confirm(desk.omar, [draft]).status_code == 404
    [saved] = results(confirm(desk.sara, [draft]))
    first = Request.objects.system("test").get(pk=saved["thing"]["id"])
    assert first.type_id == approvals.id and first.status.standard == Status.Standard.DRAFT and not first.submitted_at
    assert not AuditEntry.objects.filter(action="request.submitted", target_id=first.pk).exists()
    response = confirm(desk.sara, [draft, dispatch])
    assert states(response) == [(1, "done", None), (2, "done", None)]
    assert all(row["thing"]["ref"] == saved["thing"]["ref"] for row in results(response))
    assert confirm(desk.sara, [draft, dispatch]).json() == response.json()
    log = AuditEntry.objects.get(action="request.submitted", target_id=first.pk)
    assert log.ai_assisted and "Five years old" not in str(log.after)
    assert Request.objects.system("test").count() == 1
    assert again(first).status.standard == Status.Standard.WAITING_FOR_APPROVAL


def test_missing_or_invalid_fields_leave_an_openable_draft(ask, desk, model):
    _, response = model
    response["fill"] = {"answers": {"3": "too much", "99": "ignored"}}
    [draft, dispatch] = of("step", ask(SENTENCE, user=desk.sara))
    ids = field_ids(desk.laptop)
    assert draft["fields"]["answers"] == {}
    assert draft["marks"] == [{"field": ids["number"], "code": "not_a_number", "word": ""}]
    assert not dispatch["can_run"] and not dispatch["checked"] and dispatch["why_not"] == "answers_missing"
    assert set(dispatch["missing_answers"]) == {ids["text"], ids["checkbox"]}
    result = confirm(desk.sara, selected([draft, dispatch]))
    assert states(result) == [(1, "done", None), (2, "failed", "invalid")]
    made = Request.objects.system("test").get(pk=results(result)[0]["thing"]["id"])
    assert not made.submitted_at
    assert set(results(result)[1]["fields"]) == {ids["text"], ids["checkbox"]}


def test_corrections_cannot_change_targets_and_native_edits_make_send_stale(ask, desk, model):
    draft, dispatch = selected(of("step", ask(SENTENCE, user=desk.sara)))
    draft["fields"] = {"type_id": "different"}
    assert states(confirm(desk.sara, [draft])) == [(1, "failed", "invalid")]
    draft["fields"] = {"title": "Corrected title"}
    [saved] = results(confirm(desk.sara, [draft]))
    made_id = saved["thing"]["id"]
    dispatch["fields"] = {"draft": 2}
    assert states(confirm(desk.sara, [dispatch])) == [(2, "failed", "invalid")]
    dispatch["fields"] = {}
    service.save_draft(desk.sara, made_id, title="Different draft after review")
    dispatch["anyway"] = True
    assert states(confirm(desk.sara, [dispatch])) == [(2, "failed", "request_changed")]
    assert not Request.objects.system("test").get(pk=made_id).submitted_at


def test_confirm_rechecks_who_may_submit_and_read(ask, desk, model):
    rows = selected(of("step", ask(SENTENCE, user=desk.sara)))
    with changes.change(desk.mona, "Changed audience") as change:
        set_people(change, desk.laptop, viewers=[person(desk.omar)])
    assert states(confirm(desk.sara, rows)) == [(1, "failed", "request_changed"), (2, "needs_step", None)]
    rows = selected(of("step", ask(SENTENCE, user=desk.sara)))
    with changes.change(desk.mona, "Closed to Sara") as change:
        set_people(change, desk.laptop, requesters=[person(desk.mona)])
    assert states(confirm(desk.sara, rows)) == [(1, "failed", "type_closed"), (2, "needs_step", None)]
    assert not Request.objects.system("test").exists()


def test_arabic_form_words_resolve_to_native_values(ask, desk, model):
    _, response = model
    response["fill"] = {
        "title": "استبدال الحاسوب",
        "answers": {"1": "T14", "3": "٠", "4": "2027-06-17", "5": "13 بوصة", "6": "لا"},
    }
    # Catalogues use the published option label. A number written in Arabic still goes through the native decimal field.
    [draft, dispatch] = of("step", ask("أحتاج حاسوبًا جديدًا", user=desk.sara))
    ids = field_ids(desk.laptop)
    [section] = draft["request_type"]["form"]["sections"]
    dropdown = next(q for q in section["questions"] if q["type"] == "dropdown")
    assert draft["fields"]["answers"] == {
        ids["text"]: "T14",
        ids["number"]: "0",
        ids["date"]: "2027-06-17",
        ids["dropdown"]: dropdown["options"][0]["id"],
        ids["checkbox"]: False,
    }
    assert not dispatch["can_run"] and dispatch["missing_answers"] == [ids["checkbox"]]
