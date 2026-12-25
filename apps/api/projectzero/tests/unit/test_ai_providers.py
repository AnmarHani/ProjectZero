# SPDX-License-Identifier: AGPL-3.0-only

import json
import socket

import pytest
import uvicorn
from asgiref.sync import async_to_sync

from projectzero.ai import client, connections, prompts, providers
from projectzero.ai.connection_models import (
    CAPABILITIES,
    PROVIDER_ANTHROPIC,
    PROVIDER_GEMINI,
    PROVIDER_OPENAI,
    PROVIDER_OPENAI_COMPATIBLE,
    AIConnection,
)
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("ai_connections")]


def _run_asgi(app):
    """Context manager running an ASGI test app on a local non-loopback IP so SSRF checks allow it."""
    import threading
    import time

    host = socket.gethostbyname(socket.gethostname())
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]

    config = uvicorn.Config(app, host=host, port=port, log_level="critical")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    until = time.monotonic() + 5
    while not server.started and time.monotonic() < until:
        time.sleep(0.01)

    class Handle:
        url = f"http://{host}:{port}"

        def close(self):
            server.should_exit = True
            thread.join(timeout=5)

    return Handle()


class MockProviderApp:
    """ASGI server simulating OpenAI, Anthropic, and Gemini endpoints with inspection."""

    def __init__(self, mode="ok"):
        self.mode = mode
        self.requests = []
        self.headers = []
        self.paths = []

    async def __call__(self, scope, receive, send):
        body, more = b"", True
        while more:
            message = await receive()
            body, more = body + message.get("body", b""), message.get("more_body", False)
        headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        path = scope["path"]
        self.paths.append(path)
        self.headers.append(headers)
        parsed = json.loads(body) if body else None
        self.requests.append(parsed)

        if self.mode == "redirect":
            await send({"type": "http.response.start", "status": 302, "headers": [(b"location", b"/elsewhere")]})
            await send({"type": "http.response.body", "body": b""})
            return
        if self.mode == "auth_error":
            await self._json(send, 401, {"error": {"message": "SECRET-AUTH-ERROR"}})
            return
        if self.mode == "server_error":
            await self._json(send, 500, {"error": {"message": "SECRET-500"}})
            return
        if self.mode == "bad_json":
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-type", b"text/event-stream")],
                }
            )
            await send({"type": "http.response.body", "body": b"data: {broken\n\n"})
            return

        # Model listing
        if path == "/v1/models" and scope["method"] == "GET":
            await self._json(send, 200, {"data": [{"id": "claude-sonnet-4"}, {"id": "gpt-4o-mini"}]})
            return
        if path == "/v1beta/models" and scope["method"] == "GET":
            await self._json(
                send,
                200,
                {
                    "models": [
                        {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
                        {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
                    ]
                },
            )
            return

        # Streaming responses
        if path == "/v1/messages":
            await self._anthropic_stream(send, parsed)
            return
        if ":streamGenerateContent" in path:
            await self._gemini_stream(send, parsed)
            return
        if path == "/v1/chat/completions":
            await self._openai_stream(send, parsed)
            return
        await self._json(send, 404, {"error": "SECRET-404"})

    async def _json(self, send, status, data):
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": json.dumps(data).encode()})

    async def _sse(self, send, events):
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"text/event-stream")],
            }
        )
        for line in events:
            await send({"type": "http.response.body", "body": f"data: {line}\n\n".encode(), "more_body": True})
        await send({"type": "http.response.body", "body": b""})

    async def _anthropic_stream(self, send, parsed):
        if parsed and parsed.get("tool_choice"):
            events = [
                json.dumps(
                    {
                        "type": "content_block_delta",
                        "delta": {"type": "input_json_delta", "partial_json": '{"days": 7}'},
                    }
                ),
                json.dumps({"type": "message_stop"}),
            ]
        else:
            events = [
                json.dumps(
                    {
                        "type": "content_block_delta",
                        "delta": {"type": "thinking_delta", "thinking": "SECRET-THINKING"},
                    }
                ),
                json.dumps(
                    {
                        "type": "content_block_delta",
                        "delta": {"type": "text_delta", "text": "Hello <thi"},
                    }
                ),
                json.dumps(
                    {
                        "type": "content_block_delta",
                        "delta": {"type": "text_delta", "text": "nk>HIDDEN</think>Claude"},
                    }
                ),
                json.dumps({"type": "message_stop"}),
            ]
        await self._sse(send, events)

    async def _gemini_stream(self, send, parsed):
        if parsed and parsed.get("generationConfig", {}).get("responseJsonSchema"):
            text = '{"days": 7}'
        else:
            text = "Hello Gemini"
        events = [
            json.dumps({"candidates": [{"content": {"parts": [{"text": "SECRET-THOUGHT", "thought": True}]}}]}),
            json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}),
        ]
        await self._sse(send, events)

    async def _openai_stream(self, send, parsed):
        events = [
            json.dumps({"choices": [{"delta": {"reasoning_content": "SECRET-OPENAI-THINK", "content": None}}]}),
            json.dumps({"choices": [{"delta": {"content": "Hello OpenAI"}}]}),
            "[DONE]",
        ]
        await self._sse(send, events)


@pytest.mark.parametrize(
    "provider, raw, expected",
    [
        (PROVIDER_OPENAI_COMPATIBLE, "http://10.0.0.5:8080/", "http://10.0.0.5:8080/v1"),
        (PROVIDER_OPENAI_COMPATIBLE, "http://10.0.0.5/ai/v1/", "http://10.0.0.5/ai/v1"),
        (PROVIDER_OPENAI, "", "https://api.openai.com/v1"),
        (PROVIDER_OPENAI, "https://api.openai.com", "https://api.openai.com/v1"),
        (PROVIDER_ANTHROPIC, "", "https://api.anthropic.com"),
        (PROVIDER_ANTHROPIC, "https://api.anthropic.com/v1/messages/", "https://api.anthropic.com"),
        (PROVIDER_GEMINI, "", "https://generativelanguage.googleapis.com"),
        (
            PROVIDER_GEMINI,
            "https://generativelanguage.googleapis.com/v1beta/models/",
            "https://generativelanguage.googleapis.com",
        ),
    ],
)
def test_normalize_base_url(provider, raw, expected):
    assert providers.normalize_base_url(provider, raw) == expected


def test_anthropic_adapter_models_stream_reasoning_and_schema():
    app = MockProviderApp()
    handle = _run_asgi(app)
    try:
        listed = async_to_sync(client.models)(handle.url, "sk-ant-SECRET", provider=PROVIDER_ANTHROPIC)
        assert listed == ["claude-sonnet-4", "gpt-4o-mini"]
        assert app.headers[0]["x-api-key"] == "sk-ant-SECRET"
        assert app.headers[0]["anthropic-version"] == providers.ANTHROPIC_VERSION

        async def collect(schema=None):
            settings = {
                "enabled": True,
                "provider": PROVIDER_ANTHROPIC,
                "base_url": handle.url,
                "api_key": "sk-ant-SECRET",
                "model": "claude-sonnet-4",
                "first_word_seconds": 10,
                "last_test": {"schema_ok": True},
            }
            messages = [{"role": "system", "content": "Be brief"}, {"role": "user", "content": "Hi"}]
            return [p async for p in client.stream(messages, 100, schema=schema, settings=settings)]

        answer = "".join(async_to_sync(collect)())
        assert answer == "Hello Claude"
        assert "SECRET-THINKING" not in answer and "HIDDEN" not in answer
        assert app.requests[1]["system"] == "Be brief"
        assert app.requests[1]["messages"] == [{"role": "user", "content": "Hi"}]

        structured = "".join(
            async_to_sync(collect)(schema={"type": "object", "properties": {"days": {"type": "integer"}}})
        )
        assert json.loads(structured) == {"days": 7}
        assert app.requests[2]["tool_choice"] == {"type": "tool", "name": "answer"}
    finally:
        handle.close()


def test_gemini_adapter_models_stream_reasoning_and_schema():
    app = MockProviderApp()
    handle = _run_asgi(app)
    try:
        listed = async_to_sync(client.models)(handle.url, "gem-SECRET", provider=PROVIDER_GEMINI)
        assert listed == ["gemini-2.5-flash"]
        assert app.headers[0]["x-goog-api-key"] == "gem-SECRET"
        assert "gem-SECRET" not in app.paths[0]

        async def collect(schema=None):
            settings = {
                "enabled": True,
                "provider": PROVIDER_GEMINI,
                "base_url": handle.url,
                "api_key": "gem-SECRET",
                "model": "gemini-2.5-flash",
                "first_word_seconds": 10,
                "last_test": {"schema_ok": True},
            }
            messages = [{"role": "system", "content": "Be crisp"}, {"role": "user", "content": "Hi"}]
            return [p async for p in client.stream(messages, 100, schema=schema, settings=settings)]

        answer = "".join(async_to_sync(collect)())
        assert answer == "Hello Gemini"
        assert "SECRET-THOUGHT" not in answer
        assert app.requests[1]["systemInstruction"] == {"parts": [{"text": "Be crisp"}]}
        assert app.requests[1]["contents"] == [{"role": "user", "parts": [{"text": "Hi"}]}]

        structured = "".join(
            async_to_sync(collect)(schema={"type": "object", "properties": {"days": {"type": "integer"}}})
        )
        assert json.loads(structured) == {"days": 7}
        assert app.requests[2]["generationConfig"]["responseMimeType"] == "application/json"
    finally:
        handle.close()


def test_openai_adapter_strips_chat_template_kwargs_and_reasoning():
    app = MockProviderApp()
    handle = _run_asgi(app)
    try:

        async def collect():
            settings = {
                "enabled": True,
                "provider": PROVIDER_OPENAI,
                "base_url": f"{handle.url}/v1",
                "api_key": "sk-openai-SECRET",
                "model": "gpt-4o-mini",
                "first_word_seconds": 10,
                "last_test": {"schema_ok": True},
            }
            return [
                p
                async for p in client.stream(
                    [{"role": "user", "content": "Hi"}],
                    50,
                    schema={"type": "object"},
                    extra={"chat_template_kwargs": {"enable_thinking": False}, "top_p": 0.9},
                    settings=settings,
                )
            ]

        answer = "".join(async_to_sync(collect)())
        assert answer == "Hello OpenAI"
        assert "chat_template_kwargs" not in app.requests[0]
        assert app.requests[0]["top_p"] == 0.9
        assert "response_format" in app.requests[0]
        assert async_to_sync(client.properties)(handle.url, "sk", provider=PROVIDER_OPENAI) == {
            "context_tokens": None,
            "slots": None,
        }
    finally:
        handle.close()


@pytest.mark.parametrize(
    "provider",
    [PROVIDER_OPENAI_COMPATIBLE, PROVIDER_OPENAI, PROVIDER_ANTHROPIC, PROVIDER_GEMINI],
)
@pytest.mark.parametrize(
    "mode, expected_status",
    [("redirect", 302), ("auth_error", 401), ("server_error", 500), ("bad_json", None)],
)
def test_all_adapters_refuse_redirects_and_normalize_errors(provider, mode, expected_status):
    app = MockProviderApp(mode=mode)
    handle = _run_asgi(app)
    try:
        settings = {
            "enabled": True,
            "provider": provider,
            "base_url": handle.url,
            "api_key": "sk-SECRET",
            "model": "m",
            "first_word_seconds": 5,
            "last_test": None,
        }

        async def collect():
            return [p async for p in client.stream([{"role": "user", "content": "hi"}], 10, settings=settings)]

        with pytest.raises(client.AiError) as error:
            async_to_sync(collect)()
        assert error.value.code == "ai_no_answer"
        assert error.value.status == expected_status
        assert "SECRET" not in str(error.value)
        assert len(app.paths) == 1, "redirects must never be followed"
    finally:
        handle.close()


def test_encrypted_key_wiped_when_url_or_provider_changes(workspace, make_user):
    admin = make_user("admin@example.com")
    give(admin, "admin", ORG)
    conn = connections.create_connection(
        admin,
        {
            "name": "Local",
            "provider": PROVIDER_OPENAI_COMPATIBLE,
            "base_url": "http://10.0.0.5:8080",
            "api_key": "SECRET-KEY-123",
            "model": "qwen",
        },
    )
    assert conn.has_api_key
    assert "SECRET-KEY-123" not in conn.api_key_encrypted
    assert conn.get_api_key() == "SECRET-KEY-123"

    # Changing only the name or model keeps the key.
    connections.update_connection(admin, conn, {"name": "Renamed", "model": "qwen2"})
    conn.refresh_from_db()
    assert conn.get_api_key() == "SECRET-KEY-123"

    # Changing the base URL wipes the key.
    connections.update_connection(admin, conn, {"base_url": "http://10.0.0.6:8080"})
    conn.refresh_from_db()
    assert not conn.has_api_key and conn.get_api_key() == ""

    # Setting a key again, then changing the provider wipes it too.
    connections.update_connection(admin, conn, {"api_key": "SECRET-KEY-456"})
    conn.refresh_from_db()
    assert conn.get_api_key() == "SECRET-KEY-456"

    connections.update_connection(admin, conn, {"provider": PROVIDER_ANTHROPIC, "confirm_public": True})
    conn.refresh_from_db()
    assert not conn.has_api_key and conn.get_api_key() == ""
    assert AIConnection.objects.filter(pk=conn.pk).exists()


def test_capability_prompts_in_both_languages():
    for cap in CAPABILITIES:
        en = prompts.capability_prompt(cap, "Org rule", "en")
        ar = prompts.capability_prompt(cap, "قاعدة المؤسسة", "ar")
        assert en.endswith("Org rule") and len(en) > 40
        assert ar.endswith("قاعدة المؤسسة") and len(ar) > 20
    # Existing task-specific system message stays untouched when extra_instructions is empty.
    existing = [{"role": "system", "content": "TASK"}, {"role": "user", "content": "hi"}]
    assert prompts.with_extra_instructions(existing, "text", "") == existing
    assert prompts.with_extra_instructions(existing, "text", "EXTRA")[0]["content"] == "TASK\n\nEXTRA"
    # Without a system message, built-in capability prompt is prepended.
    added = prompts.with_extra_instructions([{"role": "user", "content": "hi"}], "dashboards", "EXTRA")
    assert added[0]["role"] == "system" and "EXTRA" in added[0]["content"]
