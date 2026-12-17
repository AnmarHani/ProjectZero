# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from django.test import Client

from orgdesk.core.audit_models import AuditEntry
from orgdesk.items.personal_models import PersonalTask

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-29")]

URL = "/api/od/me/personal-tasks/"


@pytest.fixture
def signed_in(make_user):
    def sign_in(name):
        client = Client()
        client.force_login(make_user(f"{name}@example.com"))

        def send(method, path="", body=None):
            return client.generic(method.upper(), URL + path, json.dumps(body), "application/json")

        return send

    return sign_in


@pytest.fixture
def sara(signed_in):
    return signed_in("sara")


def titles(person):
    return [task["title"] for task in person("get").json()["results"]]


@pytest.mark.fr("FR-29.1")
def test_keeps_what_the_person_wrote(sara):
    task = {
        "title": "Renew passport",
        "notes": "Two photos",
        "due_on": "2026-12-20",
        "priority": "high",
        "checklist": [{"text": "Photos", "done": True}, {"text": "Form", "done": False}],
    }
    made = sara("post", body=task)
    assert made.status_code == 201
    given = {key: made.json()[key] for key in ("id", "created_at")}
    assert made.json() == {**task, **given, "done_at": None}
    assert sara("get").json() == {"results": [made.json()]}

    path = f"{made.json()['id']}/"
    changed = sara("patch", path, {"priority": "none", "due_on": None}).json()
    assert changed == made.json() | {"priority": "none", "due_on": None}
    assert sara("patch", path, {"done": True}).json()["done_at"]
    assert sara("patch", path, {"done": False}).json()["done_at"] is None
    assert sara("delete", path).status_code == 204
    assert titles(sara) == []


def test_the_next_one_due_comes_first_and_finished_ones_last(sara):
    for title, rest in {
        "no date": {},
        "later": {"due_on": "2027-01-01"},
        "done": {"due_on": "2026-01-01", "done": True},
        "soon": {"due_on": "2026-12-18"},
    }.items():
        assert sara("post", body={"title": title, **rest}).status_code == 201
    assert titles(sara) == ["soon", "later", "no date", "done"]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "title"),
        ({"title": "  "}, "title"),
        ({"title": "x" * 256}, "title"),
        ({"title": "x", "priority": "highest"}, "priority"),
        ({"title": "x", "due_on": "tomorrow"}, "due_on"),
        ({"title": "x", "checklist": [{"done": True}]}, "checklist"),
        ({"title": "x", "checklist": [{"text": "x"}] * 101}, "checklist"),
    ],
)
def test_names_the_answer_that_needs_a_correction(sara, body, field):
    response = sara("post", body=body)
    assert (response.status_code, response.json()["code"]) == (422, "invalid")
    assert list(response.json()["details"]["fields"]) == [field]
    assert titles(sara) == []


@pytest.mark.fr("FR-29.2")
def test_exists_for_nobody_else(sara, signed_in):
    path = f"{sara('post', body={'title': 'Doctor'}).json()['id']}/"
    omar = signed_in("omar")
    assert titles(omar) == []
    unknown = omar("patch", "11111111-1111-4111-8111-111111111111/", {"title": "Mine"})
    for method in ("patch", "delete"):
        answer = omar(method, path, {"title": "Mine"})
        assert (answer.status_code, answer.content) == (404, unknown.content)
    assert titles(sara) == ["Doctor"]
    assert Client().get(URL).status_code == 401
    assert not AuditEntry.objects.exists()


@pytest.mark.fr("FR-29.2")
def test_cannot_be_asked_for_without_naming_the_owner():
    for ask in (PersonalTask.objects.all, PersonalTask.objects.count, lambda: PersonalTask.objects.get(title="x")):
        with pytest.raises(RuntimeError, match="objects.of"):
            ask()
