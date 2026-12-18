# SPDX-License-Identifier: AGPL-3.0-only

import json
import logging
import socket

import pytest
from asgiref.sync import async_to_sync
from django.db import connection
from django.test import AsyncClient, Client

from orgdesk.ai import address, check, config, limits
from orgdesk.core.audit_models import AuditEntry
from orgdesk.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-31")]

URL, MODELS, TEST = "/api/od/settings/ai/", "/api/od/settings/ai/models/", "/api/od/ai/test"
JSON = {"content_type": "application/json"}


@pytest.fixture
def admin(workspace, make_user):
    person = make_user("huda@example.com", first_name="Huda")
    give(person, "org_admin", ORG)
    return person


@pytest.fixture
def call(admin):
    client = Client()
    client.force_login(admin)

    def run(method, url, body=None):
        return client.generic(method, url, json.dumps(body) if body is not None else "", **JSON)

    return run


@pytest.fixture(autouse=True)
def empty_line():
    limits._valkey().delete(limits.RUNNING, limits.LINE, limits.WAITING)


@pytest.fixture
def outside(monkeypatch):
    """`ai.example` is a server on the public internet."""
    real = socket.getaddrinfo

    def resolve(host, *args, **kwargs):
        return real("93.184.215.14" if host == "ai.example" else host, *args, **kwargs)

    monkeypatch.setattr(address.socket, "getaddrinfo", resolve)


def test_only_who_manages_the_ai_opens_it(workspace, make_user, admin):
    client = Client()
    client.force_login(make_user("sara@example.com"))
    for method, url in (("GET", URL), ("PUT", URL), ("POST", MODELS), ("POST", TEST)):
        assert client.generic(method, url, "{}", **JSON).status_code == 403, url


def test_the_settings_are_saved_and_the_key_is_never_shown(call, fake_ai):
    first = call("GET", URL).json()
    assert (first["enabled"], first["address"], first["key_set"], first["last_test"]) == (False, "", False, None)

    body = {"address": f" {fake_ai.url}/ ", "key": "MARKER-KEY", "model": "plain", "enabled": True, "parallel": 2}
    answer = call("PUT", URL, body)
    assert answer.status_code == 200
    saved = answer.json()
    assert saved == first | {"address": fake_ai.url, "model": "plain", "enabled": True, "parallel": 2, "key_set": True}
    assert "MARKER-KEY" not in answer.content.decode() + call("GET", URL).content.decode()
    assert config.get()["api_key"] == "MARKER-KEY"

    entry = AuditEntry.objects.get(action="ai.settings_changed")
    assert entry.after["LLM_BASE_URL"] == fake_ai.url and "LLM_API_KEY" in entry.after["keys"]
    assert "MARKER-KEY" not in str([entry.before, entry.after])


@pytest.mark.fr("FR-31.12")
def test_another_address_deletes_the_key(call, fake_ai):
    call("PUT", URL, {"address": fake_ai.url, "key": "old-key"})
    assert call("PUT", URL, {"address": f"{fake_ai.url}/", "model": "plain", "key": ""}).json()["key_set"]
    assert not call("PUT", URL, {"address": f"{fake_ai.url}/other/v1"}).json()["key_set"]
    assert config.get()["api_key"] == ""


def test_switching_on_needs_a_server_and_a_model(call, fake_ai):
    assert call("PUT", URL, {"enabled": True}).json()["code"] == "ai_incomplete"
    refused = call("PUT", URL, {"enabled": True, "address": fake_ai.url})
    assert (refused.status_code, refused.json()["code"]) == (409, "ai_incomplete")
    assert call("GET", URL).json()["address"] == "", "a refused change saves nothing"


@pytest.mark.parametrize(
    "typed, code",
    [
        ("http://169.254.169.254/", "not_allowed"),
        ("file:///etc/passwd", "not_http"),
        ("http://127.0.0.1:8000", "this_server"),
        ("http://sara:MARKER-KEY@10.0.0.5:8080", "with_password"),
        ("http://nowhere.invalid", "not_found"),
    ],
)
def test_addresses_that_are_always_refused(call, typed, code):
    for method, url, body in (
        ("PUT", URL, {"confirm_public": True}),
        ("POST", MODELS, {}),
        ("POST", TEST, {"model": "x"}),
    ):
        answer = call(method, url, {"address": typed, **body})
        assert (answer.status_code, answer.json()["code"]) == (422, code), url
        assert "MARKER" not in answer.content.decode()
    assert config.get()["address"] == ""


@pytest.mark.fr("FR-31.13")
def test_a_server_on_the_internet_needs_a_yes(call, outside):
    body = {"address": "https://ai.example", "model": "big"}
    refused = call("PUT", URL, body)
    assert (refused.status_code, refused.json()["code"]) == (409, "public_address")
    assert call("PUT", URL, {**body, "confirm_public": True}).status_code == 200
    assert call("PUT", URL, {**body, "parallel": 3}).status_code == 200, "only a new address asks again"


def test_the_models_of_a_server(call, fake_ai):
    fake_ai.offers, fake_ai.key = ["small", "large"], "right"
    answer = call("POST", MODELS, {"address": fake_ai.url, "key": "right"})
    assert answer.json() == {"models": ["large", "small"], "warning": None}

    refused = call("POST", MODELS, {"address": fake_ai.url, "key": "wrong"})
    assert (refused.status_code, refused.json()["code"]) == (422, "key_refused")
    assert "SECRET" not in refused.content.decode()
    assert call("POST", MODELS, {"address": f"{fake_ai.url}/elsewhere"}).json()["code"] == "key_refused"


def test_the_stored_key_goes_only_to_its_own_server(call, fake_ai):
    call("PUT", URL, {"address": fake_ai.url, "key": "right"})
    fake_ai.key = "right"
    assert call("POST", MODELS, {"address": f"{fake_ai.url}/"}).status_code == 200
    assert call("POST", MODELS, {"address": f"{fake_ai.url}/v2"}).json()["code"] == "key_refused"


def test_something_that_is_no_ai_server(call, fake_ai):
    assert call("POST", MODELS, {"address": f"{fake_ai.url}/elsewhere"}).json()["code"] == "not_an_ai_server"
    with socket.create_server(("0.0.0.0", 0)) as free:
        port = free.getsockname()[1]
    nobody = f"http://{socket.gethostbyname(socket.gethostname())}:{port}"
    answer = call("POST", MODELS, {"address": nobody}).json()
    assert answer["code"] == "nobody_listens" and str(port) in answer["message"]


# The test of the connection


@pytest.fixture
def try_out(admin, fake_ai):
    """The events of one test."""

    async def read(body):
        client = AsyncClient()
        await client.aforce_login(admin)
        response = await client.post(TEST, body, **JSON)
        assert response.status_code == 200
        return "".join([chunk.decode() async for chunk in response])

    def run(model="proposals", **body):
        text = async_to_sync(read)({"address": fake_ai.url, "model": model, **body})
        events = [event.partition("\ndata: ") for event in text.strip().split("\n\n") if not event.startswith(":")]
        return [(name.removeprefix("event: "), json.loads(data)) for name, _, data in events]

    return run


@pytest.mark.fr("FR-31.4")
def test_a_server_that_works(try_out, call, fake_ai):
    (first, seconds), (last, report) = try_out()
    assert (first, last) == ("first_word", "done") and seconds["seconds"] == report["first_word_seconds"]
    assert (report["reachable"], report["model_found"], report["proposal_readable"]) == (True, True, True)
    assert report["words_per_second"] > 0 and report["problem"] is None and report["explanation"] is None
    assert fake_ai.requests[0]["max_tokens"] <= 200

    assert call("GET", URL).json()["last_test"] is None, "it was about a server that is not saved"
    call("PUT", URL, {"address": fake_ai.url, "model": "proposals"})
    assert call("GET", URL).json()["last_test"] == report
    assert call("PUT", URL, {"model": "plain"}).json()["last_test"] is None


@pytest.mark.parametrize(
    "model, found, problem",
    [("gone", False, "model_missing"), ("refuse", True, "not_an_ai_server"), ("plain", True, "unreadable")],
)
def test_what_goes_wrong_is_explained(try_out, model, found, problem):
    report = try_out(model)[-1][1]
    assert (report["reachable"], report["model_found"], report["problem"]) == (True, found, problem)
    assert report["explanation"] and "SECRET" not in json.dumps(report)


def test_a_server_that_is_gone_is_explained_in_the_persons_language(try_out, admin):
    admin.profile.language = "ar"
    admin.profile.save()
    with socket.create_server(("0.0.0.0", 0)) as free:
        port = free.getsockname()[1]
    report = try_out("plain", address=f"http://{socket.gethostbyname(socket.gethostname())}:{port}")[-1][1]
    assert (report["reachable"], report["problem"]) == (False, "nobody_listens")
    assert "لا شيء" in report["explanation"]


@pytest.mark.fr("FR-34.46")
def test_how_fast_it_is_and_whether_it_keeps_a_form(try_out, fake_ai):
    report = try_out()[-1][1]
    assert (report["schema_ok"], report["context_tokens"], report["slots"]) == (True, None, None)
    assert report["band"] == "fast" and report["plan_seconds"] < 10
    form = fake_ai.requests[1]
    assert form["response_format"]["json_schema"]["schema"] == check.FORM and form["max_tokens"] <= 50
    assert form["chat_template_kwargs"] == {"enable_thinking": False}

    fake_ai.props = {"default_generation_settings": {"n_ctx": 4096, "params": {}}, "total_slots": 4, "x": "SECRET"}
    report = try_out()[-1][1]
    assert (report["context_tokens"], report["slots"], report["lines"]) == (4096, 4, 20)
    fake_ai.props = {"default_generation_settings": "SECRET", "total_slots": "SECRET"}
    report = try_out()[-1][1]
    assert (report["context_tokens"], report["slots"], report["lines"]) == (None, None, None)


@pytest.mark.fr("FR-34.46")
def test_a_server_without_forms_works_all_the_same(try_out, fake_ai):
    assert try_out("plain")[-1][1]["schema_ok"] is False, "it ignores the form and answers with a sentence"
    fake_ai.refuses = {"response_format"}
    report = try_out()[-1][1]
    assert (report["schema_ok"], report["problem"], report["band"]) == (False, None, "fast")
    report = try_out("gone")[-1][1]
    assert (report["schema_ok"], report["band"], report["plan_seconds"]) == (None, "unknown", None)


def test_nothing_that_was_said_is_kept(try_out, caplog):
    caplog.set_level(logging.DEBUG)
    try_out()
    assert "SECRET" not in caplog.text and "Order the boxes" not in caplog.text
    with connection.cursor() as cursor:
        for table in connection.introspection.table_names(cursor):
            cursor.execute(f'SELECT count(*) FROM "{table}" t WHERE t::text LIKE %s', ["%SECRET%"])
            assert cursor.fetchone()[0] == 0, table


def test_one_person_at_a_time_also_here(try_out, monkeypatch):
    monkeypatch.setattr(limits, "ASK_AGAIN_SECONDS", 0.05)
    monkeypatch.setattr(limits, "SECONDS", 1)
    assert limits.acquire("omar", 1) == 0
    events = try_out()
    assert events[0] == ("waiting", {"position": 1}) and events[-1][0] == "done"
    assert limits._valkey().zcard(limits.RUNNING) == 0
