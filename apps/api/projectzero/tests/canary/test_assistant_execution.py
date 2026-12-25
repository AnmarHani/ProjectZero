# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A signature identifies a proposal. Only the caller's current rights can authorize its execution."""

import uuid

import pytest
from django.test import RequestFactory

from projectzero.ai.assistant import actions
from projectzero.ai.run_models import Run, RunStep
from projectzero.core.errors import not_found_response
from projectzero.items.personal_models import PersonalTask
from projectzero.tests.ai import put
from projectzero.tests.canary.allow import ALLOW
from projectzero.tests.canary.calls import Call
from projectzero.tests.canary.fixture import AUTHORS
from projectzero.tests.canary.personas import PERSONAS
from projectzero.tests.canary.sweep import Answer, leaks
from projectzero.tests.canary.test_sweep import SIGNED_OUT
from projectzero.tests.contract.test_assistant_run import URL, signed
from projectzero.tests.office import task
from plane.db.models import Issue, IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant", "security")]


def _actions(ids, task_id):
    return [
        actions.make("item.change", {"item_id": ids.issue, "title": "Revised title"}, before={"title": "Old title"}),
        actions.make("item.comment", {"item_id": ids.issue, "text": "Reviewed"}),
        actions.make("item.create", {"project_id": ids.project, "title": "New item"}),
        actions.make("personal.move", {"task_id": str(task_id), "project_id": ids.project}, before={"done": False}),
    ]


def _confirm(canary, person, client, steps):
    response = client.post(URL, {"steps": steps}, content_type="application/json")
    answer = Answer(response.status_code, response.content.decode(), str(response.headers))
    call = Call(URL.lstrip("/"), "POST", "", URL, "")
    assert leaks(canary, {(person, call): answer}) == {}
    return response


def _content():
    # Inspect before pytest rolls back. The general sweep's ask() would already have undone any write.
    return (
        set(Issue.objects.values_list("id", "name")),
        set(IssueComment.objects.values_list("id", flat=True)),
        RunStep.objects.count(),
    )


@pytest.mark.parametrize("person", PERSONAS)
def test_confirm_as_each_persona(canary, clients, person):
    put(LLM_ENABLED="1", LLM_BASE_URL="http://10.0.0.5:8080", LLM_MODEL="small")
    client = clients[person]
    before = _content()
    side = "b" if person == AUTHORS["a"] else "a"
    ids = canary.ids[side]
    author = canary.people[AUTHORS[side]]
    foreign = uuid.uuid4()
    proposals = signed(author, foreign, *_actions(ids, ids.personal_task))
    expected = not_found_response(RequestFactory().get("/")).content
    [corrupt] = signed(canary.people.get(person, author), foreign, _actions(ids, ids.personal_task)[0])
    corrupt["signed"] += "x"
    for steps in (proposals, [corrupt]):
        reply = _confirm(canary, person, client, steps)
        if person in SIGNED_OUT:
            assert reply.status_code == 401
        else:
            assert (reply.status_code, reply.content) == (404, expected)
    assert not Run.objects.filter(id=foreign).exists()

    if person not in SIGNED_OUT:
        user = canary.people[person]
        own = task(user, "Keep this personal")
        # Both private projects have an editor in common. Even that editor cannot act in the queue.
        denied = []
        codes = []
        for key in ("a", "b", "q"):
            if person in ALLOW[f"item_{key}"] and person != "viewer":
                continue
            operations = _actions(canary.ids[key], own.id)
            denied.extend(operations)
            codes.extend(["no_right" if person in ALLOW[f"item_{key}"] else "not_found"] * len(operations))
        # Even someone who can write to the project cannot take the author's own private task.
        denied.append(
            actions.make("personal.change", {"task_id": ids.personal_task, "done": True}, before={"done": False})
        )
        codes.append("not_found")
        plan = uuid.uuid4()
        forged = signed(user, plan, *denied)
        for step in forged:
            step["anyway"] = True
        reply = _confirm(canary, person, client, forged)
        assert reply.status_code == 200, reply.content
        results = reply.json()["results"]
        assert [(row["n"], row["state"], row["code"]) for row in results] == [
            (n, "failed", code) for n, code in enumerate(codes, 1)
        ]
        assert all(row["thing"] is None and row["now"] == {} for row in results)
        assert PersonalTask.objects.of(user.id).filter(id=own.id).exists()
    assert PersonalTask.objects.of(author.id).filter(id=ids.personal_task, done_at=None).exists()
    assert _content() == before


def test_emergency_can_open_the_lent_item_only_on_its_page(canary, clients):
    page = clients["emergency_access"].get(f"/api/pz/items/{canary.ids['a'].item_number}/")
    assert page.status_code == 200
    marker = next(marker for marker, field in canary.fields.items() if field == "item_a: item")
    assert marker in page.content.decode()
