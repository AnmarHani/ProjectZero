# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (imported pytest fixtures)

"""An answer to a form starts an automation, and it reads no more than its author may."""

import pytest

from projectzero.auto.flow_models import FlowRun
from projectzero.forms import forms
from projectzero.forms.form_models import Answer
from projectzero.org import changes
from projectzero.tests.contract.test_forms import lina, omar, sara  # noqa: F401
from projectzero.tests.desk import caller, person
from projectzero.tests.flows import ROOT, draft, flow, node, output, settle, try_out
from projectzero.tests.form_kit import ITEMS, item, publish, quick_proof, send, visitor  # noqa: F401
from projectzero.tests.give import ORG, give

pytestmark = [
    pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("forms"), pytest.mark.feature("automations")
]  # fmt: skip

OPEN = {"who": "anybody"}


@pytest.fixture(autouse=True)
def admins(sara, omar):
    """Whoever makes an automation of the whole organization."""
    give(sara, "admin", ORG)
    give(omar, "admin", ORG)


def nodes(form, **more):
    text = "{{ trigger.answers['What is your name?'] }} | {{ trigger.summary }} | {{ trigger.form.name }}"
    return (
        node("n1", "form_answered", form=str(form.id)),
        node("n2", "set_values", rows=[{"name": "said", "value": text}]),
    )


def test_an_answer_starts_it_once(sara):
    form, other = publish(sara, settings=OPEN), publish(sara, settings=OPEN)
    flow(sara, None, *nodes(form))
    assert send(visitor(), other, proof=True).status_code == 201
    assert send(visitor(), form, proof=True).status_code == 201
    settle()
    [run] = FlowRun.objects.all()
    assert run.status == "done", run.error
    # The text of a choice and not its ID, and no line for a question without an answer.
    said = "What is your name?: Sara\nWhich colour?: Blue\nHow was it?: 4"
    assert output(run, "n2") == {"said": f"Sara | {said} | {form.name}"}
    assert run.input["by"] is None and run.input["day"]


def test_an_answer_that_is_changed_does_not_start_it_again(sara, lina):
    form = publish(sara, settings={"change": True, "once": True})
    flow(sara, None, *nodes(form))
    assert send(caller(lina), form).status_code == 201
    changed = send(caller(lina), form, {"name": "Lina", "colour": "blue1", "rating": 2}, method="PUT")
    assert changed.status_code == 200, changed.content
    settle()
    assert FlowRun.objects.count() == 1


def test_the_author_must_be_able_to_read_the_answers(sara, omar):
    form = publish(sara, settings=OPEN)
    rule = draft(omar, None, *nodes(form))
    shown = caller(omar)("GET", f"{ROOT}{rule.id}/").json()
    assert [(each["code"], each["field"]) for each in shown["problems"]] == [("unavailable", "form")]

    shared = publish(sara, settings=OPEN, read=[person(omar)])
    flow(omar, None, *nodes(shared))
    with changes.automatic():
        forms.share(shared, sara, [], [])
        shared.save()
    send(visitor(), shared, proof=True)
    settle()
    # Nothing in the list of runs says that somebody answered.
    assert not FlowRun.objects.filter(input__isnull=False).exists()


def test_an_anonymous_form_is_neither_offered_nor_taken(sara, lina):
    hidden, plain = publish(sara, settings={"anonymous": True}), publish(sara)
    steps = caller(sara)("GET", "automation/catalogue/").json()["steps"]
    [field] = next(step for step in steps if step["kind"] == "form_answered")["fields"]
    assert [option["value"] for option in field["options"]] == [str(plain.id)]
    assert list(field["options"][0]["sample"]["answers"]) == [question["title"] for question in ITEMS]
    shown = caller(sara)("GET", f"{ROOT}{draft(sara, None, *nodes(hidden)).id}/").json()
    assert [each["code"] for each in shown["problems"]] == ["anonymous_form"]


def test_a_test_takes_the_newest_answer_or_an_empty_one(sara):
    form = publish(sara, [item("first", "short_text", "Name"), item("second", "short_text", "Name")], OPEN)
    rule = draft(sara, None, *nodes(form))
    assert try_out(sara, rule).input["answers"] == {"Name": "", "Name (2)": ""}
    send(visitor(), form, {"first": "A", "second": "B"}, proof=True)
    assert Answer.objects.count() == 1
    assert try_out(sara, rule).input["answers"] == {"Name": "A", "Name (2)": "B"}
