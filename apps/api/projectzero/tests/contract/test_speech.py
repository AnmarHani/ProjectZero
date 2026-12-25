# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from projectzero.ai import speech
from projectzero.core import secrets
from projectzero.core.audit_models import AuditEntry
from projectzero.tests.contract.test_ai_settings import outside  # noqa: F401
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("ai_connections")]

SETTINGS, SPEAK, ME = "/api/pz/settings/ai/speech/", "/api/pz/ai/speech/", "/api/pz/me/"


@pytest.fixture
def admin(workspace, make_user):
    person = make_user("huda@example.com", first_name="Huda")
    give(person, "admin", ORG)
    client = Client()
    client.force_login(person)
    return client


@pytest.fixture
def sara(workspace, make_user):
    client = Client()
    client.force_login(make_user("sara@example.com"))
    cache.clear()
    return client


def put(client, **values):
    return client.put(SETTINGS, json.dumps(values), content_type="application/json")


def say(client, recording=None, language="en"):
    audio = SimpleUploadedFile("speech.wav", speech._silence() if recording is None else recording, "audio/wav")
    return client.post(SPEAK, {"audio": audio, "language": language})


def test_only_who_manages_the_ai_sets_the_server(sara):
    assert sara.get(SETTINGS).status_code == 403
    assert put(sara, address="").status_code == 403


def test_a_server_that_works_is_kept_and_everybody_can_speak(admin, sara, fake_ai):
    assert sara.get(ME).json()["speech"] is False
    fake_ai.key = "s3cret"
    answer = put(admin, address=f"{fake_ai.url}/", key="s3cret")
    assert answer.json() == {"address": fake_ai.url, "model": "whisper-1", "key_set": True}
    assert sara.get(ME).json()["speech"] is True

    fake_ai.requests.clear()
    assert say(sara, language="ar").json() == {"text": "Order two laptops"}
    assert fake_ai.requests == [{"model": "whisper-1", "language": "ar", "recording": True}]

    entry = AuditEntry.objects.get(action="ai.speech_changed")
    assert entry.after["keys"] == ["SPEECH_API_KEY", "SPEECH_BASE_URL", "SPEECH_MODEL"]
    assert "s3cret" not in json.dumps([entry.before, entry.after, admin.get(SETTINGS).json()])


def test_a_server_that_does_not_work_is_not_kept(admin, fake_ai):
    assert put(admin, address=fake_ai.url).status_code == 200
    refused = put(admin, address=fake_ai.url, model="refuse")
    assert (refused.status_code, refused.json()["code"]) == (422, "not_a_speech_server")
    assert "SECRET" not in refused.content.decode()
    fake_ai.key = "other"
    assert put(admin, address=fake_ai.url).json()["code"] == "key_refused"
    assert put(admin, address=fake_ai.url.rsplit(":", 1)[0] + ":9").json()["code"] == "nobody_listens"
    assert put(admin, address="ftp://x").json()["code"] == "not_http"
    assert admin.get(SETTINGS).json() == {"address": fake_ai.url, "model": "whisper-1", "key_set": False}


def test_a_key_never_goes_to_another_server(admin, fake_ai):
    secrets.write({"SPEECH_BASE_URL": "http://10.1.1.1:9000"})
    secrets.write({"SPEECH_API_KEY": "s3cret"})
    assert put(admin, address=fake_ai.url).json()["key_set"] is False
    assert secrets.get_value("SPEECH_API_KEY") == ""


def test_a_server_on_the_internet_needs_a_yes(admin, outside):  # noqa: F811
    answer = put(admin, address="https://ai.example")
    assert (answer.status_code, answer.json()["code"]) == (409, "public_address")


def test_without_an_address_browsers_do_it_again(admin, sara, fake_ai):
    put(admin, address=fake_ai.url)
    assert put(admin, address="").json() == {"address": "", "model": "", "key_set": False}
    assert sara.get(ME).json()["speech"] is False
    assert say(sara).json()["code"] == "speech_off"


def test_only_recordings_of_two_minutes_go_out(admin, sara, fake_ai):
    put(admin, address=fake_ai.url)
    fake_ai.requests.clear()
    assert say(sara, b"<html>").json()["code"] == "not_a_recording"
    assert say(sara, bytes(speech.MAX_BYTES + 1)).status_code == 413
    assert say(sara, language="fr").status_code == 422
    assert Client().post(SPEAK).status_code == 401
    assert fake_ai.requests == []


def test_a_server_that_went_away_is_said_so(admin, sara, fake_ai):
    put(admin, address=fake_ai.url)
    fake_ai.key = "a new one"
    answer = say(sara)
    assert (answer.status_code, answer.json()["code"]) == (422, "speech_no_answer")
    secrets.write({"SPEECH_BASE_URL": fake_ai.url.rsplit(":", 1)[0] + ":9"})
    assert say(sara).json()["code"] == "speech_unreachable"
