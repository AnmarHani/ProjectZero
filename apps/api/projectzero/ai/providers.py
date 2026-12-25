# SPDX-License-Identifier: AGPL-3.0-only

"""Normalized provider adapters for OpenAI-compatible, OpenAI, Anthropic, and Gemini APIs.

Every adapter uses `_CheckedNetwork`, refuses redirects, disables env proxies, strips reasoning blocks,
normalizes errors into `AiError`, and never logs prompts, keys, or answers.
"""

import asyncio
import json
import time
from contextlib import asynccontextmanager
from urllib.parse import quote, urlsplit

import httpx

from projectzero.ai.connection_models import (
    DEFAULT_BASE_URLS,
    PROVIDER_ANTHROPIC,
    PROVIDER_GEMINI,
    PROVIDER_OPENAI,
    PROVIDER_OPENAI_COMPATIBLE,
)

ANTHROPIC_VERSION = "2023-06-01"


def normalize_base_url(provider, base_url):
    """Normalize a provider base URL for storage and requests."""
    cleaned = (base_url or "").strip().rstrip("/")
    if not cleaned:
        return DEFAULT_BASE_URLS.get(provider, "")
    if provider in (PROVIDER_OPENAI_COMPATIBLE, PROVIDER_OPENAI):
        return cleaned if urlsplit(cleaned).path else f"{cleaned}/v1"
    if provider == PROVIDER_ANTHROPIC:
        for suffix in ("/v1/messages", "/v1"):
            if cleaned.endswith(suffix):
                return cleaned.removesuffix(suffix).rstrip("/")
        return cleaned
    if provider == PROVIDER_GEMINI:
        for suffix in ("/v1beta/models", "/v1beta"):
            if cleaned.endswith(suffix):
                return cleaned.removesuffix(suffix).rstrip("/")
        return cleaned
    return cleaned


def raw_address(provider, base_url):
    """The human-entered address (falling back to provider default when blank)."""
    cleaned = (base_url or "").strip().rstrip("/")
    return cleaned or DEFAULT_BASE_URLS.get(provider, "")


def _split_system(messages):
    """Separate system prompts from conversation messages."""
    system_parts, conversation = [], []
    for message in messages:
        role = message.get("role", "user")
        content = message.get("content", "")
        if role == "system":
            if content:
                system_parts.append(str(content))
        else:
            conversation.append({"role": "assistant" if role == "assistant" else "user", "content": str(content)})
    return "\n\n".join(system_parts), conversation


def _within_deadline(start, spoke, first_word_seconds, total_seconds):
    return start + (total_seconds if spoke else min(first_word_seconds, total_seconds)) - time.monotonic()


def _make_http_client(checked_network_cls, connect_seconds, total_seconds):
    transport = httpx.AsyncHTTPTransport()
    # httpx has no public option for this; test_ai_client.py guards against upgrades moving it.
    transport._pool._network_backend = checked_network_cls()
    return httpx.AsyncClient(
        transport=transport,
        timeout=httpx.Timeout(total_seconds, connect=connect_seconds),
        follow_redirects=False,
        trust_env=False,
    )


async def _iter_sse_data(response, within):
    """Yield raw `data:` payloads from an SSE HTTP response, checking deadlines on every line."""
    lines = aiter(response.aiter_lines())
    while (line := await within(anext(lines, None))) is not None:
        if not line or line.startswith(":") or line.startswith("event:"):
            continue
        if line.startswith("data:"):
            data = line[5:].lstrip()
            if data == "[DONE]":
                return
            yield data


@asynccontextmanager
async def _guarded_http(client_mod):
    http = _make_http_client(client_mod._CheckedNetwork, client_mod.CONNECT_SECONDS, client_mod.TOTAL_SECONDS)
    async with http:
        try:
            yield http
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise client_mod.AiError("ai_unreachable") from None
        except (httpx.HTTPError, ValueError):
            raise client_mod.AiError("ai_no_answer") from None


class ProviderAdapter:
    provider = ""
    supports_model_listing = True
    supports_props = False

    def __init__(self, client_mod):
        self.client_mod = client_mod

    async def list_models(self, base_url, api_key):
        raise NotImplementedError

    async def stream(self, messages, max_tokens, *, model, base_url, api_key, schema=None, extra=None, settings=None):
        raise NotImplementedError

    async def properties(self, base_url, api_key):
        return {"context_tokens": None, "slots": None}


class OpenAICompatibleAdapter(ProviderAdapter):
    provider = PROVIDER_OPENAI_COMPATIBLE
    supports_props = True

    async def list_models(self, base_url, api_key):
        root = normalize_base_url(self.provider, base_url)
        async with self.client_mod.connect(root, api_key) as api:
            try:
                page = await asyncio.wait_for(api.models.list(), self.client_mod.CONNECT_SECONDS)
                return [str(model.id) for model in page.data]
            except TimeoutError:
                raise self.client_mod.AiError("ai_no_answer") from None
            except (AttributeError, TypeError):
                raise self.client_mod.AiError("ai_no_answer", 200) from None

    async def properties(self, base_url, api_key):
        if not self.supports_props:
            return {"context_tokens": None, "slots": None}
        found = None
        root = normalize_base_url(self.provider, base_url)
        try:
            async with self.client_mod.connect(root, api_key) as api:
                props_url = f"{root.removesuffix('/v1')}/props"
                found = await asyncio.wait_for(api.get(props_url, cast_to=object), self.client_mod.CONNECT_SECONDS)
        except (self.client_mod.AiError, TimeoutError):
            pass
        found = found if isinstance(found, dict) else {}
        of_one_answer = found.get("default_generation_settings")
        numbers = {
            "context_tokens": of_one_answer.get("n_ctx") if isinstance(of_one_answer, dict) else None,
            "slots": found.get("total_slots"),
        }
        return {name: value if isinstance(value, int) else None for name, value in numbers.items()}

    def _options(self, schema, extra, settings):
        options = {}
        if (settings.get("last_test") or {}).get("schema_ok"):
            if schema:
                form = {"name": "answer", "schema": schema}
                options["response_format"] = {"type": "json_schema", "json_schema": form}
            extra_body = {**(self.client_mod.NO_THINKING if schema else {}), **(extra or {})}
            if extra_body:
                options["extra_body"] = extra_body
        return options

    async def stream(self, messages, max_tokens, *, model, base_url, api_key, schema=None, extra=None, settings=None):
        settings = settings or {}
        root = normalize_base_url(self.provider, base_url)
        options = self._options(schema, extra, settings)
        start = time.monotonic()
        thinking, spoke = self.client_mod._Thinking(), False
        first_word_seconds = settings.get("first_word_seconds", 120)

        async def within(step):
            left = _within_deadline(start, spoke, first_word_seconds, self.client_mod.TOTAL_SECONDS)
            try:
                return await asyncio.wait_for(step, left)
            except TimeoutError:
                raise self.client_mod.AiError("cut_short" if thinking.started else "ai_no_answer") from None

        async with self.client_mod.connect(root, api_key) as api:
            answer = await within(
                api.chat.completions.create(
                    model=model, messages=messages, max_tokens=max_tokens, stream=True, **options
                )
            )
            async with answer:
                chunks = aiter(answer)
                while (chunk := await within(anext(chunks, None))) is not None:
                    delta = chunk.choices[0].delta if chunk.choices else None
                    # A reasoning model may think before its first word; it is alive, so keep waiting.
                    spoke = spoke or bool(delta and (delta.content or getattr(delta, "reasoning_content", None)))
                    if delta and delta.content and (text := thinking.feed(delta.content)):
                        yield text
            if text := thinking.rest():
                yield text
        if not thinking.started:
            raise self.client_mod.AiError("ai_no_answer")


class OpenAIAdapter(OpenAICompatibleAdapter):
    provider = PROVIDER_OPENAI
    supports_props = False

    def _options(self, schema, extra, settings):
        options = {}
        if (settings.get("last_test") or {}).get("schema_ok") and schema:
            options["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}
        # OpenAI's official API rejects llama.cpp's `chat_template_kwargs`.
        cleaned_extra = {k: v for k, v in (extra or {}).items() if k != "chat_template_kwargs"}
        if cleaned_extra and (settings.get("last_test") or {}).get("schema_ok"):
            options["extra_body"] = cleaned_extra
        return options


class AnthropicAdapter(ProviderAdapter):
    provider = PROVIDER_ANTHROPIC

    def _headers(self, api_key):
        headers = {"anthropic-version": ANTHROPIC_VERSION, "content-type": "application/json"}
        if api_key:
            headers["x-api-key"] = api_key
        return headers

    async def list_models(self, base_url, api_key):
        root = normalize_base_url(self.provider, base_url)
        async with _guarded_http(self.client_mod) as http:
            try:
                response = await asyncio.wait_for(
                    http.get(f"{root}/v1/models", headers=self._headers(api_key)),
                    self.client_mod.CONNECT_SECONDS,
                )
            except TimeoutError:
                raise self.client_mod.AiError("ai_no_answer") from None
            if response.status_code >= 300:
                raise self.client_mod.AiError("ai_no_answer", response.status_code)
            payload = response.json()
            data = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(data, list):
                raise self.client_mod.AiError("ai_no_answer", 200)
            return [str(item["id"]) for item in data if isinstance(item, dict) and item.get("id")]

    async def stream(self, messages, max_tokens, *, model, base_url, api_key, schema=None, extra=None, settings=None):
        settings = settings or {}
        root = normalize_base_url(self.provider, base_url)
        system_text, conversation = _split_system(messages)
        if not conversation:
            conversation = [{"role": "user", "content": ""}]
        body = {"model": model, "max_tokens": max_tokens, "stream": True, "messages": conversation}
        if system_text:
            body["system"] = system_text
        if schema and (settings.get("last_test") or {}).get("schema_ok"):
            body["tools"] = [{"name": "answer", "description": "Structured answer", "input_schema": schema}]
            body["tool_choice"] = {"type": "tool", "name": "answer"}

        start = time.monotonic()
        thinking, spoke = self.client_mod._Thinking(), False
        first_word_seconds = settings.get("first_word_seconds", 120)

        async def within(step):
            left = _within_deadline(start, spoke, first_word_seconds, self.client_mod.TOTAL_SECONDS)
            try:
                return await asyncio.wait_for(step, left)
            except TimeoutError:
                raise self.client_mod.AiError("cut_short" if thinking.started else "ai_no_answer") from None

        async with _guarded_http(self.client_mod) as http:
            stream_ctx = http.stream("POST", f"{root}/v1/messages", headers=self._headers(api_key), json=body)
            response = await within(stream_ctx.__aenter__())
            try:
                if response.status_code >= 300:
                    raise self.client_mod.AiError("ai_no_answer", response.status_code)
                async for raw in _iter_sse_data(response, within):
                    payload = json.loads(raw)
                    if not isinstance(payload, dict):
                        raise self.client_mod.AiError("ai_no_answer")
                    if payload.get("type") == "error":
                        raise self.client_mod.AiError("ai_no_answer")
                    if payload.get("type") == "content_block_delta":
                        delta = payload.get("delta") or {}
                        delta_type = delta.get("type")
                        if delta_type == "thinking_delta":
                            spoke = True
                            continue
                        piece = delta.get("text") if delta_type == "text_delta" else None
                        if piece is None and delta_type == "input_json_delta":
                            piece = delta.get("partial_json")
                        if piece:
                            spoke = True
                            if text := thinking.feed(str(piece)):
                                yield text
            finally:
                await stream_ctx.__aexit__(None, None, None)
            if text := thinking.rest():
                yield text
        if not thinking.started:
            raise self.client_mod.AiError("ai_no_answer")


class GeminiAdapter(ProviderAdapter):
    provider = PROVIDER_GEMINI

    def _headers(self, api_key):
        headers = {"content-type": "application/json"}
        if api_key:
            headers["x-goog-api-key"] = api_key
        return headers

    async def list_models(self, base_url, api_key):
        root = normalize_base_url(self.provider, base_url)
        async with _guarded_http(self.client_mod) as http:
            try:
                response = await asyncio.wait_for(
                    http.get(f"{root}/v1beta/models", headers=self._headers(api_key)),
                    self.client_mod.CONNECT_SECONDS,
                )
            except TimeoutError:
                raise self.client_mod.AiError("ai_no_answer") from None
            if response.status_code >= 300:
                raise self.client_mod.AiError("ai_no_answer", response.status_code)
            payload = response.json()
            models = payload.get("models") if isinstance(payload, dict) else None
            if not isinstance(models, list):
                raise self.client_mod.AiError("ai_no_answer", 200)
            names = []
            for item in models:
                if not isinstance(item, dict) or not item.get("name"):
                    continue
                methods = item.get("supportedGenerationMethods")
                if isinstance(methods, list) and "generateContent" not in methods:
                    continue
                names.append(str(item["name"]).removeprefix("models/"))
            return names

    async def stream(self, messages, max_tokens, *, model, base_url, api_key, schema=None, extra=None, settings=None):
        settings = settings or {}
        root = normalize_base_url(self.provider, base_url)
        system_text, conversation = _split_system(messages)
        if not conversation:
            conversation = [{"role": "user", "content": ""}]
        contents = [
            {"role": "model" if msg["role"] == "assistant" else "user", "parts": [{"text": msg["content"]}]}
            for msg in conversation
        ]
        gen_config = {"maxOutputTokens": max_tokens}
        if schema and (settings.get("last_test") or {}).get("schema_ok"):
            gen_config["responseMimeType"] = "application/json"
            gen_config["responseJsonSchema"] = schema
        body = {"contents": contents, "generationConfig": gen_config}
        if system_text:
            body["systemInstruction"] = {"parts": [{"text": system_text}]}

        model_id = quote(model.removeprefix("models/"), safe=".-_:")
        url = f"{root}/v1beta/models/{model_id}:streamGenerateContent?alt=sse"
        start = time.monotonic()
        thinking, spoke = self.client_mod._Thinking(), False
        first_word_seconds = settings.get("first_word_seconds", 120)

        async def within(step):
            left = _within_deadline(start, spoke, first_word_seconds, self.client_mod.TOTAL_SECONDS)
            try:
                return await asyncio.wait_for(step, left)
            except TimeoutError:
                raise self.client_mod.AiError("cut_short" if thinking.started else "ai_no_answer") from None

        async with _guarded_http(self.client_mod) as http:
            stream_ctx = http.stream("POST", url, headers=self._headers(api_key), json=body)
            response = await within(stream_ctx.__aenter__())
            try:
                if response.status_code >= 300:
                    raise self.client_mod.AiError("ai_no_answer", response.status_code)
                async for raw in _iter_sse_data(response, within):
                    payload = json.loads(raw)
                    if not isinstance(payload, dict):
                        raise self.client_mod.AiError("ai_no_answer")
                    candidates = payload.get("candidates") or []
                    if not candidates:
                        continue
                    content = candidates[0].get("content") or {}
                    for part in content.get("parts") or []:
                        if not isinstance(part, dict):
                            continue
                        if part.get("thought"):
                            spoke = True
                            continue
                        if piece := part.get("text"):
                            spoke = True
                            if text := thinking.feed(str(piece)):
                                yield text
            finally:
                await stream_ctx.__aexit__(None, None, None)
            if text := thinking.rest():
                yield text
        if not thinking.started:
            raise self.client_mod.AiError("ai_no_answer")


_ADAPTERS = {
    PROVIDER_OPENAI_COMPATIBLE: OpenAICompatibleAdapter,
    PROVIDER_OPENAI: OpenAIAdapter,
    PROVIDER_ANTHROPIC: AnthropicAdapter,
    PROVIDER_GEMINI: GeminiAdapter,
}


def adapter_for(provider, client_mod):
    cls = _ADAPTERS.get(provider)
    if cls is None:
        raise ValueError(f"Unknown AI provider: {provider!r}")
    return cls(client_mod)
