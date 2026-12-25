# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

"""An approval belongs to one actor and one review of one active assignment."""

import pytest

from projectzero.ai.assistant import meta
from projectzero.core.audit_models import AuditEntry
from projectzero.req import queues
from projectzero.req.models import Assignment, Decision
from projectzero.tests.ai import put
from projectzero.tests.contract.test_assistant_run import confirm, results, states
from projectzero.tests.desk import ask_approval, asked, caller, desk, person, staff, step  # noqa: F401
from projectzero.tests.office import ask, of, office  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]


def number(request):
    return queues.number(request.issue)


def reviewed(events):
    assert [event for event, _ in events] == ["kind", "plan", *(["step"] * len(of("step", events))), "done"]
    return [{"signed": row["signed"], "fields": {}, "anyway": False} for row in of("step", events)]


def test_only_my_current_approvals_are_offered_without_a_model(ask, fake_ai, desk, staff):
    user, other = staff["Huda"], staff["Adam"]
    first = ask_approval(desk, step("Budget", person(user)), step("Security", person(other)))
    second = ask_approval(desk, step("Travel", person(user)))
    unrelated = ask_approval(desk, step("Private", person(other)))
    assert "request.approve" in meta.available(user)
    assert "request.approve" not in meta.available(desk.sara)
    for question in ("What requests are waiting for my approval?", "ما الطلبات التي تنتظر موافقتي؟"):
        [queue] = of("approvals", ask(question, user=user))
        assert not queue["clarify"] and not queue["more"]
        assert queue["rows"] == [
            {
                "id": str(request.pk),
                "ref": number(request),
                "title": request.issue.name,
                "step": label,
                "link": f"/{request.issue.workspace.slug}/browse/{number(request)}/",
            }
            for request, label in [(first, "Budget"), (second, "Travel")]
        ]
    [queue] = of("approvals", ask("My pending approvals", user=other))
    assert [row["ref"] for row in queue["rows"]] == [number(unrelated)]
    [queue] = of("approvals", ask("My approvals", user=desk.sara))
    assert queue == {"rows": [], "more": False, "clarify": False}
    for ref in ("all", "them", number(unrelated), "IT-99999", "Budget", "IT-1 and reject IT-2"):
        events = ask(f"Approve {number(first)}, {ref}", user=user)
        assert not of("step", events) and not of("plan", events)
        [queue] = of("approvals", events)
        assert queue["clarify"] and number(unrelated) not in str(queue)
    assert not Decision.objects.of(first, second, unrelated).exists()
    assert not fake_ai.requests


def test_arabic_review_only_records_checked_requests_once_via_the_normal_endpoint(ask, fake_ai, desk, staff):
    user = staff["Huda"]
    first = ask_approval(desk, step("Budget", person(user)))
    second = ask_approval(desk, step("Travel", person(user)))
    events = ask(f"وافق على الطلبين {number(second)}، و{number(first)} و{number(second)}", user=user)
    choices = of("step", events)
    assert [row["thing"]["ref"] for row in choices] == [number(second), number(first)]
    assert all(row["kind"] == "request.approve" and row["fields"] == {"comment": ""} for row in choices)
    selected = reviewed(events)[:1]
    assert not Decision.objects.of(first, second).exists()
    assert confirm(staff["Adam"], selected).status_code == 404
    selected[0]["fields"] = {"assignment_id": str(asked(user, first).id)}
    assert states(confirm(user, selected)) == [(1, "failed", "invalid")]
    selected[0]["fields"] = {"comment": "Reviewed quote"}
    response = confirm(user, selected)
    assert states(response) == [(1, "done", None)]
    [result] = results(response)
    assert result["thing"]["ref"] == number(second)
    assert confirm(user, selected).json() == response.json()
    made = Decision.objects.of(first, second).get()
    assert made.request_id == second.pk and made.decided_by == user.id
    assert made.decision == "approve" and made.comment == "Reviewed quote"
    log = AuditEntry.objects.get(action="request.decided", target_id=second.pk, actor_id=user.id)
    assert log.ai_assisted and "Reviewed quote" not in str(log.after)
    assert not fake_ai.requests


def test_changed_assignments_do_not_block_other_selected_requests_or_allow_anyway(ask, desk, staff):
    user, other = staff["Huda"], staff["Adam"]
    earlier = ask_approval(desk, step("Budget", person(user), person(other), rule="any"), step("Next", person(user)))
    current = ask_approval(desk, step("Travel", person(user)))
    sent = reviewed(ask(f"Approve {number(earlier)} and {number(current)}", user=user))
    sent[0]["anyway"] = True
    path = f"approvals/{asked(other, earlier).pk}/decide/"
    assert caller(other)("POST", path, {"decision": "approve"}).status_code == 200
    assert states(confirm(user, sent)) == [(1, "failed", "approval_changed"), (2, "done", None)]
    assert asked(user, earlier, 2).state == Assignment.State.WAITING
    assert Decision.objects.of(earlier).get().decided_by == other.id


def test_recheck_the_version_and_eligibility_even_when_the_person_can_still_read(ask, desk, staff):
    user = staff["Huda"]
    request = ask_approval(desk, step("Budget", person(user)))
    sent = reviewed(ask(f"Approve request {number(request)}", user=user))
    request.issue.name = "Material revision"
    request.issue.save()
    assert states(confirm(user, sent)) == [(1, "failed", "approval_changed")]
    sent = reviewed(ask(f"Approve request {number(request)}", user=user))
    assignment = asked(user, request)
    assignment.state = Assignment.State.REMOVED
    assignment.save()
    assert states(confirm(user, sent)) == [(1, "failed", "approval_changed")]
    assert not Decision.objects.of(request).exists()


def test_switching_ai_off_blocks_reviewed_approvals(ask, desk, staff):
    user = staff["Huda"]
    request = ask_approval(desk, step("Budget", person(user)))
    sent = reviewed(ask(f"Approve {number(request)}", user=user))
    put(LLM_ENABLED="0")
    assert confirm(user, sent).status_code == 409
    assert not Decision.objects.of(request).exists()
