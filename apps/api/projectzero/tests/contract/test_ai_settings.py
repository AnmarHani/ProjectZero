# SPDX-License-Identifier: AGPL-3.0-only

import json
import logging
import socket

import pytest
from asgiref.sync import async_to_sync
from django.db import connection
from django.test import AsyncClient, Client

from projectzero.ai import address, advice, check, config, limits
from projectzero.ai.connection_models import AICapabilityAssignment, AIConnection
from projectzero.core.audit_models import AuditEntry
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("ai_connections")]

URL, MODELS, TEST = "/api/pz/settings/ai/", "/api/pz/settings/ai/models/", "/api/pz/ai/test"
JSON = {"content_type": "application/json"}


@pytest.fixture
def admin(workspace, make_user):
    person = make_user("huda@example.com", first_name="Huda")
    give(person, "admin", ORG)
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
    limits._valkey().delete(limits.RUNNING, limits.LINE, limits.WAITING, limits.ORGANIZATION)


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
    assert saved.pop("recommended") != first.pop("recommended"), "now there is a server to test"
    assert saved == first | {"address": fake_ai.url, "model": "plain", "enabled": True, "parallel": 2, "key_set": True}
    assert "MARKER-KEY" not in answer.content.decode() + call("GET", URL).content.decode()
    assert config.get()["api_key"] == "MARKER-KEY"

    entry = AuditEntry.objects.get(action="ai.settings_changed")
    assert entry.after["LLM_BASE_URL"] == fake_ai.url and "LLM_API_KEY" in entry.after["keys"]
    assert "MARKER-KEY" not in str([entry.before, entry.after])


@pytest.mark.feature("ai_connections")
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


@pytest.mark.feature("ai_connections")
def test_nothing_goes_through_the_internet_in_the_clear(call, outside):
    answer = call("PUT", URL, {"address": "http://ai.example", "model": "big", "confirm_public": True})
    assert (answer.status_code, answer.json()["code"]) == (422, "not_https")


@pytest.mark.feature("ai_connections")
def test_a_server_on_the_internet_needs_a_yes(call, outside):
    body = {"address": "https://ai.example", "model": "big"}
    refused = call("PUT", URL, body)
    assert (refused.status_code, refused.json()["code"]) == (409, "public_address")
    assert call("PUT", URL, {**body, "confirm_public": True}).status_code == 200
    assert call("PUT", URL, {**body, "parallel": 3}).status_code == 200, "only a new address asks again"


# The limits


def test_the_limits_are_saved_and_0_is_unlimited(call):
    first = call("GET", URL).json()
    assert (first["per_person_hourly"], first["organization_daily"], first["organization_used"]) == (30, 0, 0)

    saved = call("PUT", URL, {"per_person_hourly": 0, "organization_daily": 500}).json()
    assert (saved["per_person_hourly"], saved["organization_daily"]) == (0, 500)
    entry = AuditEntry.objects.get(action="ai.settings_changed")
    assert (entry.after["LLM_PER_PERSON_HOURLY"], entry.after["LLM_ORG_DAILY"]) == ("0", "500")

    for wrong in ({"organization_daily": -1}, {"organization_daily": 100_001}, {"per_person_hourly": 1001}):
        assert call("PUT", URL, wrong).status_code == 422, wrong
    assert call("PUT", URL, {"parallel": 0}).status_code == 422, "nobody would ever get an answer"
    assert call("GET", URL).json()["organization_daily"] == 500


def test_the_use_of_the_organization_is_shown(call, admin):
    limits.check_hourly(admin.id)
    assert call("GET", URL).json()["organization_used"] == 1


def connect(capability, name, report=None, is_external=False):
    connection = AIConnection.objects.create(
        name=name,
        base_url=f"http://10.0.0.5/{name}/v1",
        model="m",
        is_external=is_external,
        last_test_report=report and {"address": f"http://10.0.0.5/{name}/v1", "model": "m", **report},
    )
    AICapabilityAssignment.objects.update_or_create(capability=capability, defaults={"connection": connection})
    return connection


def test_what_we_recommend_comes_from_the_last_test(call):
    AICapabilityAssignment.objects.all().delete()

    def recommended():
        return call("GET", URL).json()["recommended"]

    assert {row["reason"] for row in recommended().values()} == {"nothing_connected"}

    connect("chat", "one", {"plan_seconds": 60, "slots": 4, "context_tokens": 8192})
    assert recommended() == {
        "parallel": {"value": 4, "reason": "slots"},
        "context_tokens": {"value": 8192, "reason": "context_tokens"},
        "per_person_hourly": {"value": 30, "reason": "speed", "seconds": 60, "most": 60},
        "organization_daily": {"value": 0, "reason": "own_server"},
    }

    connect("text", "two", {"plan_seconds": 120, "slots": None, "context_tokens": 4096})
    found = recommended()
    assert found["parallel"] == {"value": None, "reason": "not_told"}, "the second server does not say"
    assert (found["context_tokens"]["value"], found["per_person_hourly"]["value"]) == (4096, 15), "the smaller one"

    connect("actions", "three")
    assert recommended()["parallel"] == {"value": None, "reason": "untested", "name": "three"}


def test_a_provider_that_costs_money(call):
    AICapabilityAssignment.objects.all().delete()
    connect("chat", "cloud", {"plan_seconds": 5}, is_external=True)
    found = call("GET", URL).json()["recommended"]
    assert found["parallel"] == found["per_person_hourly"] == {"value": None, "reason": "provider"}
    assert found["organization_daily"] == {"value": None, "reason": "cost"}, "no number without a reason for it"
    assert advice.recommended(40)["organization_daily"] == {"value": 80, "reason": "use", "used": 40}


def test_the_memory_is_shown_where_it_can_be_read(call, monkeypatch, tmp_path):
    machine, container = tmp_path / "meminfo", tmp_path / "memory.max"
    monkeypatch.setattr("projectzero.core.machine.MEMINFO", machine)
    monkeypatch.setattr(advice, "CONTAINER", container)
    assert call("GET", URL).json()["memory"] == {"machine": None, "container": None}
    machine.write_text("MemTotal:       2048 kB\nMemFree:         100 kB\n")
    container.write_text("max\n")
    assert advice.memory() == {"machine": 2048 * 1024, "container": 0}
    container.write_text("1048576\n")
    assert advice.memory()["container"] == 1024 * 1024
    machine.write_text("something else")
    assert advice.memory()["machine"] is None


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


@pytest.mark.feature("ai_connections")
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


@pytest.mark.feature("assistant")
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


@pytest.mark.feature("assistant")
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
