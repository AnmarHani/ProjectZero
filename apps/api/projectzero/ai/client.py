# SPDX-License-Identifier: AGPL-3.0-only

"""Talks to configured AI providers through a normalized adapter interface."""

import asyncio
import logging
import sys
from contextlib import asynccontextmanager

import httpcore
import httpx
import openai
from asgiref.sync import sync_to_async

from projectzero.ai import address, config, providers
from projectzero.ai.connection_models import PROVIDER_OPENAI_COMPATIBLE

CONNECT_SECONDS = 30
TOTAL_SECONDS = 600
# A small model that thinks first spends minutes on text that nobody gets to see.
NO_THINKING = {"chat_template_kwargs": {"enable_thinking": False}}

# In debug mode these write whole prompts and answers to the log.
for _name in ("openai", "httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)


class AiError(Exception):
    """`ai_off`, `ai_unreachable`, `ai_no_answer`, or `cut_short` when time ran out after the first word.

    `status` is the HTTP status when the server answered with a refusal.
    """

    def __init__(self, code, status=None):
        super().__init__(code)
        self.code = code
        self.status = status


class _CheckedNetwork(httpcore.AnyIOBackend):
    """Checks the address on every connection and then connects to that very address.

    A name can lead somewhere else a second after it was checked.
    """

    async def connect_tcp(self, host, port, **options):
        info = await asyncio.to_thread(address.check_host, host, port)
        error = httpcore.ConnectError(info.reason)
        for ip in info.addresses:
            try:
                return await super().connect_tcp(ip, port, **options)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as failed:
                error = failed
        raise error


@asynccontextmanager
async def connect(base_url, api_key):
    transport = httpx.AsyncHTTPTransport()
    # httpx has no option for this. test_ai_client.py fails if an update moves it.
    transport._pool._network_backend = _CheckedNetwork()
    # No proxy from the environment, and no redirects: either would lead past the check.
    http = httpx.AsyncClient(
        transport=transport,
        timeout=httpx.Timeout(TOTAL_SECONDS, connect=CONNECT_SECONDS),
        follow_redirects=False,
        trust_env=False,
    )
    async with openai.AsyncOpenAI(base_url=base_url, api_key=api_key or "none", http_client=http, max_retries=0) as api:
        try:
            yield api
        except openai.APIStatusError as error:
            raise AiError("ai_no_answer", error.status_code) from None
        except openai.APIConnectionError:
            raise AiError("ai_unreachable") from None
        except (openai.OpenAIError, httpx.HTTPError, ValueError):
            # ValueError: a line of the stream that is not JSON.
            raise AiError("ai_no_answer") from None


class _Thinking:
    """Takes out what a model writes between <think> tags. A tag may arrive in several pieces."""

    def __init__(self):
        self.held = ""
        self.inside = False
        self.started = False

    def feed(self, piece):
        self.held += piece
        shown = ""
        while True:
            tag = "</think>" if self.inside else "<think>"
            before, found, after = self.held.partition(tag)
            if found:
                shown += "" if self.inside else before
                self.held, self.inside = after, not self.inside
                continue
            # Keep back an end that may be the beginning of the tag.
            keep = next((n for n in range(min(len(tag) - 1, len(before)), 0, -1) if tag.startswith(before[-n:])), 0)
            shown += "" if self.inside else before[: len(before) - keep]
            self.held = before[len(before) - keep :]
            return self._trim(shown)

    def rest(self):
        return "" if self.inside else self._trim(self.held)

    def _trim(self, text):
        """An answer does not start with the empty lines after its thinking."""
        if not self.started:
            text = text.lstrip()
            self.started = bool(text)
        return text


async def models(base_url, api_key, *, provider=PROVIDER_OPENAI_COMPATIBLE):
    """The names of the models the server offers."""
    adapter = providers.adapter_for(provider, sys.modules[__name__])
    return await adapter.list_models(base_url, api_key)


async def properties(base_url, api_key, *, provider=PROVIDER_OPENAI_COMPATIBLE):
    """How much the model reads at once and how many people it serves at the same time (llama.cpp `/props`)."""
    adapter = providers.adapter_for(provider, sys.modules[__name__])
    return await adapter.properties(base_url, api_key)


async def stream(messages, max_tokens, *, schema=None, extra=None, settings=None):
    """Yield the answer in pieces. Closing this generator closes the connection, and the AI server stops writing.

    `settings` are those of `config.get()` or `config.for_capability(...)`, or a draft dict to try out.
    """
    settings = settings or await sync_to_async(config.get)()
    if not settings["enabled"]:
        raise AiError("ai_off")
    provider = settings.get("provider") or PROVIDER_OPENAI_COMPATIBLE
    adapter = providers.adapter_for(provider, sys.modules[__name__])
    async for piece in adapter.stream(
        messages,
        max_tokens,
        model=settings["model"],
        base_url=settings["base_url"],
        api_key=settings["api_key"],
        schema=schema,
        extra=extra,
        settings=settings,
    ):
        yield piece
