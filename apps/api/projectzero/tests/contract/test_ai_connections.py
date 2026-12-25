# SPDX-License-Identifier: AGPL-3.0-only

import importlib
import json
import socket
import uuid

import pytest
from asgiref.sync import async_to_sync
from django.apps import apps
from django.test import AsyncClient, Client

from projectzero.ai import address, config, connections, flag, limits
from projectzero.ai.assistant import actions, seal
from projectzero.ai.connection_models import (
    CAPABILITIES,
    AICapabilityAssignment,
    AIConnection,
)
from projectzero.core.audit import read as audit_read
from projectzero.tests.give import ORG, give
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Issue
from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import encrypt_data

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("ai_connections")]

CONNS = "/api/pz/ai/connections/"
MODELS = "/api/pz/ai/connections/models/"
TEST_DRAFT = "/api/pz/ai/connections/test/"
TYPES = "/api/pz/ai/types/"
ASSIGN_ALL = "/api/pz/ai/types/assign-all/"
JSON = {"content_type": "application/json"}

mig_0002 = importlib.import_module("projectzero.ai.migrations.0002_connections_and_assignments")


@pytest.fixture
def admin(workspace, make_user):
    person = make_user("huda@example.com", first_name="Huda")
    give(person, "admin", ORG)
    return person


@pytest.fixture
def call(admin):
    browser = Client()
    browser.force_login(admin)

    def run(method, url, body=None):
        return browser.generic(method, url, json.dumps(body) if body is not None else "", **JSON)

    return run


@pytest.fixture(autouse=True)
def empty_line():
    limits._valkey().delete(limits.RUNNING, limits.LINE, limits.WAITING)


@pytest.fixture
def outside(monkeypatch):
    real = socket.getaddrinfo

    def resolve(host, *args, **kwargs):
        return real(
            "93.184.215.14" if host in ("api.openai.com", "api.anthropic.com", "ai.example") else host, *args, **kwargs
        )

    monkeypatch.setattr(address.socket, "getaddrinfo", resolve)


def test_only_ai_admins_can_manage_connections_and_types(workspace, make_user):
    browser = Client()
    browser.force_login(make_user("sara@example.com"))
    fake_id = uuid.uuid4()
    for method, url in (
        ("GET", CONNS),
        ("POST", CONNS),
        ("GET", f"{CONNS}{fake_id}/"),
        ("PATCH", f"{CONNS}{fake_id}/"),
        ("DELETE", f"{CONNS}{fake_id}/"),
        ("GET", f"{CONNS}{fake_id}/usage/"),
        ("POST", MODELS),
        ("POST", f"{CONNS}{fake_id}/models/"),
        ("POST", TEST_DRAFT),
        ("POST", f"{CONNS}{fake_id}/test/"),
        ("GET", TYPES),
        ("PATCH", f"{TYPES}chat/"),
        ("POST", ASSIGN_ALL),
    ):
        assert browser.generic(method, url, "{}", **JSON).status_code == 403, (method, url)


def test_migration_imports_existing_single_server_config_and_assigns_chat_and_text(db):
    AICapabilityAssignment.objects.all().delete()
    AIConnection.objects.all().delete()
    for key, value, enc in (
        ("LLM_ENABLED", "1", False),
        ("LLM_BASE_URL", "http://10.0.0.8:8080/", False),
        ("LLM_MODEL", "qwen-local", False),
        ("LLM_API_KEY", encrypt_data("MIGRATED-SECRET"), True),
        (
            "LLM_LAST_TEST",
            json.dumps(
                {
                    "address": "http://10.0.0.8:8080",
                    "model": "qwen-local",
                    "problem": None,
                    "at": "2026-12-01T10:00:00+00:00",
                }
            ),
            False,
        ),
    ):
        InstanceConfiguration.objects.update_or_create(
            key=key, defaults={"value": value, "is_encrypted": enc, "category": "AI"}
        )

    mig_0002.migrate_existing_config(apps, None)

    conn = AIConnection.objects.get()
    assert conn.provider == "openai_compatible"
    assert conn.base_url == "http://10.0.0.8:8080"
    assert conn.model == "qwen-local"
    assert conn.get_api_key() == "MIGRATED-SECRET"
    assert conn.is_external is False
    assert conn.last_test_ok is True

    by_cap = {row.capability: row for row in AICapabilityAssignment.objects.all()}
    assert set(by_cap) == set(CAPABILITIES)
    assert by_cap["chat"].connection_id == conn.id and by_cap["chat"].allow_agentic is True
    assert by_cap["text"].connection_id == conn.id and by_cap["text"].allow_agentic is False
    assert by_cap["actions"].connection_id is None
    assert by_cap["dashboards"].connection_id is None


def test_crud_public_warning_key_wipe_and_audit_privacy(call, admin, fake_ai, outside):
    # Public address requires confirmation.
    refused = call(
        "POST", CONNS, {"name": "Cloud", "provider": "openai", "base_url": "https://ai.example", "model": "gpt-4o-mini"}
    )
    assert (refused.status_code, refused.json()["code"]) == (409, "public_address")

    created = call(
        "POST",
        CONNS,
        {
            "name": "Local LLM",
            "provider": "openai_compatible",
            "base_url": fake_ai.url,
            "api_key": "SUPER-SECRET-KEY",
            "model": "proposals",
        },
    )
    assert created.status_code == 201
    data = created.json()
    conn_id = data["id"]
    assert data["key_set"] is True and data["is_external"] is False
    assert "SUPER-SECRET-KEY" not in created.content.decode()
    assert "SUPER-SECRET-KEY" not in call("GET", CONNS).content.decode()

    # Patch URL without new key wipes encrypted key.
    patched = call("PATCH", f"{CONNS}{conn_id}/", {"base_url": f"{fake_ai.url}/alt"})
    assert patched.status_code == 200
    assert patched.json()["key_set"] is False
    assert AIConnection.objects.get(pk=conn_id).get_api_key() == ""

    # Missing connection returns 404.
    assert call("GET", f"{CONNS}{uuid.uuid4()}/").status_code == 404

    # Audit entries exclude secrets and render cleanly in EN and AR.
    entries = list(audit_read.entries(admin, {}).filter(action__startswith="ai."))
    assert {e.action for e in entries} == {"ai.connection_created", "ai.connection_updated"}
    for entry in entries:
        assert "SUPER-SECRET-KEY" not in json.dumps([entry.before, entry.after])
    for locale in ("en", "ar"):
        rendered = audit_read.shown(admin, entries, locale)
        assert all(item["sentence"] for item in rendered)


def test_models_and_live_test_persist_status(call, admin, fake_ai):
    fake_ai.offers = ["proposals", "plain"]
    conn = call(
        "POST",
        CONNS,
        {"name": "Local", "provider": "openai_compatible", "base_url": fake_ai.url, "model": "proposals"},
    ).json()
    conn_id = conn["id"]

    listed = call("POST", f"{CONNS}{conn_id}/models/")
    assert listed.status_code == 200
    assert listed.json() == {"models": ["plain", "proposals"], "warning": None}

    async def run_test(url, body=None):
        browser = AsyncClient()
        await browser.aforce_login(admin)
        resp = await browser.post(url, body or {}, **JSON)
        assert resp.status_code == 200
        return "".join([chunk.decode() async for chunk in resp])

    stream = async_to_sync(run_test)(f"{CONNS}{conn_id}/test/")
    assert "event: first_word" in stream and "event: done" in stream
    saved = call("GET", f"{CONNS}{conn_id}/").json()
    assert saved["last_test_ok"] is True and saved["last_test_at"] is not None
    assert saved["last_test_error"] == "" and saved["last_test_report"]["proposal_readable"] is True

    # Draft test does not overwrite saved connection report.
    draft_stream = async_to_sync(run_test)(
        TEST_DRAFT,
        {"provider": "openai_compatible", "base_url": fake_ai.url, "model": "gone", "connection_id": conn_id},
    )
    assert '"model_missing"' in draft_stream
    assert call("GET", f"{CONNS}{conn_id}/").json()["last_test_ok"] is True


def test_a_connection_in_use_is_deleted_only_after_a_warning(call, fake_ai):
    conn = call(
        "POST",
        CONNS,
        {"name": "Main", "provider": "openai_compatible", "base_url": fake_ai.url, "model": "plain"},
    ).json()
    conn_id = conn["id"]
    call("POST", ASSIGN_ALL, {"connection_id": conn_id})

    usage = call("GET", f"{CONNS}{conn_id}/usage/").json()
    assert usage["in_use"] is True
    assert usage["capabilities"] == list(CAPABILITIES)

    refused = call("DELETE", f"{CONNS}{conn_id}/")
    assert refused.status_code == 409
    assert refused.json()["code"] == "connection_in_use"
    assert refused.json()["details"]["capabilities"] == list(CAPABILITIES)
    assert AIConnection.objects.filter(pk=conn_id).exists()

    deleted = call("DELETE", f"{CONNS}{conn_id}/?force=1")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    assert not AIConnection.objects.filter(pk=conn_id).exists()
    assert all(row["connection_id"] is None for row in call("GET", TYPES).json()["types"])
    assert flag.ai_configured() is False


def test_assign_all_extra_instructions_audit_privacy_and_flag(call, admin, fake_ai):
    conn_a = call(
        "POST",
        CONNS,
        {"name": "Chat model", "provider": "openai_compatible", "base_url": fake_ai.url, "model": "plain"},
    ).json()
    assert call("PATCH", f"{TYPES}unknown/", {}).status_code == 404

    bulk = call("POST", ASSIGN_ALL, {"connection_id": conn_a["id"]})
    assert bulk.status_code == 200
    assert all(row["connection_id"] == conn_a["id"] and row["enabled"] for row in bulk.json()["types"])
    assert flag.ai_configured() is True

    secret_note = "PRIVATE-ORG-INSTRUCTION-XYZ"
    updated = call(
        "PATCH",
        f"{TYPES}chat/",
        {"extra_instructions": secret_note, "allow_agentic": False},
    )
    assert updated.status_code == 200
    assert updated.json()["extra_instructions"] == secret_note
    assert updated.json()["allow_agentic"] is False

    # Audit log must never store the extra_instructions text itself.
    entries = list(audit_read.entries(admin, {}).filter(action__in=("ai.type_updated", "ai.types_assigned_all")))
    assert {e.action for e in entries} == {"ai.type_updated", "ai.types_assigned_all"}
    for entry in entries:
        assert secret_note not in json.dumps([entry.before, entry.after])
    for locale in ("en", "ar"):
        rendered = audit_read.shown(admin, entries, locale)
        assert all(item["sentence"] for item in rendered)

    # Turning off all assignments keeps legacy fallback Off too.
    InstanceConfiguration.objects.update_or_create(key="LLM_ENABLED", defaults={"value": "1", "category": "AI"})
    off = call("POST", ASSIGN_ALL, {"connection_id": None})
    assert off.status_code == 200
    assert all(row["connection_id"] is None and not row["enabled"] for row in off.json()["types"])
    assert config.for_capability("chat")["enabled"] is False
    assert config.for_capability("text")["enabled"] is False
    assert flag.ai_configured() is False


def test_allow_agentic_false_blocks_plans_and_execution_server_side(office, fake_ai):  # noqa: F811
    give(office.sara, "admin", ORG)
    conn = connections.create_connection(
        office.sara,
        {"name": "Local", "provider": "openai_compatible", "base_url": fake_ai.url, "model": "plan"},
    )
    connections.update_type(office.sara, "chat", {"connection_id": conn.id, "allow_agentic": True})

    # Prepare a valid signed plan while agentic is ON.
    plan_id = uuid.uuid4()
    action = actions.make("item.create", {"project_id": str(office.web.id), "title": "Should not run"})
    step = {"signed": seal.sign(office.sara, plan_id, 1, action), "fields": {}, "anyway": False}

    # Turn agentic OFF.
    connections.update_type(office.sara, "chat", {"allow_agentic": False})

    # Ask with a `do` sentence -> refused before AI call, no plan emitted, `do` omitted from `others`.
    async def ask_stream(body):
        browser = AsyncClient()
        await browser.aforce_login(office.sara)
        resp = await browser.post("/api/pz/ai/assistant/ask", body, **JSON)
        assert resp.status_code == 200
        text = "".join([chunk.decode() async for chunk in resp])
        return [
            (part.partition("\ndata: ")[0].removeprefix("event: "), json.loads(part.partition("\ndata: ")[2]))
            for part in text.strip().split("\n\n")
            if part.startswith("event: ")
        ]

    events = async_to_sync(ask_stream)({"text": "Turn my stickies into tasks"})
    assert events[0] == ("kind", {"kind": "do", "others": ["help", "find"]})
    assert events[1][0] == "error" and events[1][1]["code"] == "agentic_disabled"
    assert not any(name in ("plan", "step") for name, _ in events)
    assert fake_ai.requests == []

    choices = async_to_sync(ask_stream)({"text": "What can you do?"})
    assert choices[1] == ("clarify", {"reason": "capabilities", "actions": []})
    assert choices[0][1]["others"] == ["help", "find"]
    department = async_to_sync(ask_stream)({"text": "Create a department called Operations"})
    assert department[1][1]["code"] == "agentic_disabled"
    assert not fake_ai.requests

    # Help Q&A still works in read-only mode, omitting `do` from `others`.
    help_events = async_to_sync(ask_stream)({"text": "How do I send a request?"})
    assert help_events[0] == ("kind", {"kind": "help", "others": ["find"]})
    assert help_events[1][0] == "help"

    # Executing the previously signed plan is refused server-side.
    browser = Client()
    browser.force_login(office.sara)
    run_resp = browser.post("/api/pz/assistant/run/", json.dumps({"steps": [step]}), **JSON)
    assert (run_resp.status_code, run_resp.json()["code"]) == (409, "agentic_disabled")
    assert not Issue.objects.exists()


def test_capability_routing_sends_text_and_chat_to_separate_connections(workspace, make_user, fake_ai):
    admin = make_user("admin@example.com")
    give(admin, "admin", ORG)
    chat_conn = connections.create_connection(
        admin,
        {"name": "Chat", "provider": "openai_compatible", "base_url": fake_ai.url, "model": "help_answer"},
    )
    text_conn = connections.create_connection(
        admin,
        {"name": "Text", "provider": "openai_compatible", "base_url": fake_ai.url, "model": "plain"},
    )
    connections.update_type(admin, "chat", {"connection_id": chat_conn.id, "extra_instructions": "CHAT-RULE"})
    connections.update_type(admin, "text", {"connection_id": text_conn.id, "extra_instructions": "TEXT-RULE"})

    async def write_once():
        browser = AsyncClient()
        await browser.aforce_login(admin)
        resp = await browser.post(
            "/api/pz/ai/write",
            {"action": "improve", "text": "The printer is broken."},
            **JSON,
        )
        assert resp.status_code == 200
        return "".join([chunk.decode() async for chunk in resp])

    out = async_to_sync(write_once)()
    assert "event: done" in out
    assert fake_ai.requests[-1]["model"] == "plain"
    assert "TEXT-RULE" in fake_ai.requests[-1]["messages"][0]["content"]
