# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.test import Client

from projectzero.core import hooks
from projectzero.core.audit_models import AuditEntry
from projectzero.org.models import Person

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("people")]


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com", first_name="Sara", language="ar")


@pytest.fixture
def omar(make_user):
    return make_user("omar@example.com", first_name="Omar")


@pytest.fixture
def call(omar):
    """Omar calls the address of a person."""
    client = Client()
    client.force_login(omar)

    def send(user_id, body=None):
        url = f"/api/pz/people/{user_id}/"
        return client.get(url) if body is None else client.patch(url, json.dumps(body), "application/json")

    return send


@pytest.fixture
def may_manage_people(monkeypatch, omar):
    def can(user_id, permission, place):
        return (user_id, permission, place) == (omar.id, "org.people.manage", {"organization": True})

    monkeypatch.setitem(hooks._hooks, "can", can)


def test_anyone_signed_in_can_look_somebody_up(call, sara):
    assert call(sara.id).json() == {
        "id": str(sara.id),
        "display_name": "sara",
        "email": "sara@example.com",
        "manager": None,
        "locale": "ar",
    }
    assert Client().get(f"/api/pz/people/{sara.id}/").status_code == 401


@pytest.mark.feature("access")
def test_changing_a_person_needs_the_permission(call, sara, omar):
    for user in (sara, omar):
        response = call(user.id, {"manager": str(sara.id), "locale": "en"})
        assert (response.status_code, response.json()["code"]) == (403, "forbidden")
    sara.profile.refresh_from_db()
    assert sara.profile.language == "ar"
    assert not Person.objects.filter(manager__isnull=False).exists()


def test_sets_the_manager_and_the_language(call, sara, omar, may_manage_people, workspace):
    answer = call(sara.id, {"manager": str(omar.id), "locale": "en", "reason": "She joined"}).json()
    assert (answer["manager"], answer["locale"]) == ({"id": str(omar.id), "display_name": "omar"}, "en")
    entry = AuditEntry.objects.get(action="person.manager_changed")
    assert (entry.actor_id, entry.after) == (omar.id, {"manager_id": str(omar.id)})
    assert "omar" not in json.dumps([entry.before, entry.after])

    assert call(sara.id, {"locale": "ar"}).json()["manager"], "a key that is left out stays as it is"
    assert call(sara.id, {"manager": None}).json()["manager"] is None


def test_refusals_can_be_shown(call, sara, omar, may_manage_people, workspace):
    call(sara.id, {"manager": str(omar.id), "reason": "She joined"})
    loop = call(omar.id, {"manager": str(sara.id)})
    assert (loop.status_code, loop.json()["code"]) == (409, "manager_loop")
    assert loop.json()["message"].startswith("The person you chose already reports")

    for body in ({"manager": str(uuid.uuid4())}, {"locale": "fr"}):
        response = call(sara.id, body)
        assert (response.status_code, response.json()["code"]) == (422, "invalid")
        assert response.json()["details"]["fields"].keys() == body.keys()


def test_nobody_is_there_for_an_unknown_id_or_the_system(call, make_user, may_manage_people):
    system = make_user("system@projectzero.invalid", is_bot=True, is_active=False)
    for user_id in (uuid.uuid4(), system.id):
        assert call(user_id).status_code == 404
        assert call(user_id, {"locale": "en"}).status_code == 404
