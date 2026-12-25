# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (imported pytest fixtures)

"""Answers to forms in a dashboard."""

from datetime import date

import pytest
from freezegun import freeze_time

from projectzero.forms.form_models import Answer
from projectzero.ins import cards, drill
from projectzero.tests.contract.test_forms import omar, sara  # noqa: F401
from projectzero.tests.desk import caller, person
from projectzero.tests.form_kit import item, publish, send

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards", "forms")]

BY_FORM = {"source": "form_answers", "measures": [{"fn": "count"}], "group_by": {"key": "form"}}


def groups(user, spec=BY_FORM, kind="bar"):
    found = cards.compute(kind, spec, user.pk)
    assert not found["error"], found["error"]
    return {group["label"]: group["values"][0] for group in found["groups"]}


@freeze_time("2026-12-16T08:00:00Z")
def test_only_answers_that_the_reader_may_read(sara, omar):
    lunch = publish(sara, title="Lunch", read=[person(omar)])
    party = publish(sara, title="Party")
    for form in (lunch, lunch, party):
        send(caller(omar), form)
    assert groups(sara) == {"Lunch": 2, "Party": 1} and groups(omar) == {"Lunch": 2}
    of_party = BY_FORM | {"filters": {"form__in": str(party.id)}}
    assert groups(sara, of_party) == {"Party": 1} and groups(omar, of_party) == {}

    [row, _] = drill.list_items("bar", BY_FORM, omar.pk, group={"key": str(lunch.id)})["results"]
    assert row == {
        "id": row["id"],
        "kind": "form_answer",
        "form_id": lunch.id,
        "name": "Lunch",
        "answered_on": date(2026, 12, 16),
    }
    days = BY_FORM | {"group_by": {"key": "answered_on", "bucket": "day"}}
    assert [count for count in groups(sara, days, "line").values() if count] == [3]
    Answer.objects.filter(form=lunch).update(day=date(2026, 11, 1))
    this_month = {"filters": {"answered_on__relative": "this:m"}}
    assert groups(sara, BY_FORM | this_month) == {"Party": 1}


def test_an_anonymous_form_counts_from_the_fifth_answer_on(sara, omar):
    form = publish(sara, title="Mood", settings={"anonymous": True})
    for _ in range(4):
        send(caller(omar), form)
    assert groups(sara) == {}
    send(caller(omar), form)
    assert groups(sara) == {"Mood": 5}


def test_points(sara, omar):
    form = publish(sara, [item("four", "yes_no", "Is it four?", right=True, points=4)], quiz="at_once")
    for answer in (True, False):
        send(caller(omar), form, {"four": answer})
    points = {"source": "form_answers", "measures": [{"fn": "avg", "key": "answer_score"}]}
    assert cards.compute("number", points, sara.pk)["total"]["values"] == ["2"]
