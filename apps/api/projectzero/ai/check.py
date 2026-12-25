# SPDX-License-Identifier: AGPL-3.0-only

"""Whether an AI server can do what we ask of it, in words for an org admin. What it says is never shown or kept."""

import json
import time
from contextlib import aclosing
from urllib.parse import urlsplit

from asgiref.sync import async_to_sync, sync_to_async
from django.utils import timezone

from projectzero.ai import address, client, config, limits, providers, sse
from projectzero.ai.assistant import sources
from projectzero.ai.connection_models import PROVIDER_OPENAI_COMPATIBLE, AIConnection
from projectzero.core import i18n
from projectzero.core.errors import Conflict, Invalid
from plane.license.models import InstanceConfiguration

QUESTION = (
    "Write three tasks for moving to a new office. Give each task one line of JSON that looks like "
    '{"title": "Order the boxes"}. Write nothing else.'
)
ANSWER_TOKENS = 150
# The question does not say that a form is wanted, so a server that ignores the form answers with a sentence.
FORM_QUESTION = "How many days does a week have?"
FORM = {
    "type": "object",
    "properties": {"days": {"type": "integer"}},
    "required": ["days"],
    "additionalProperties": False,
}
FORM_TOKENS = 30

# Words a second, from which on the assistant works that way.
FAST, USABLE = 8, 1
# What the model writes for a plan of five actions.
PLAN_WORDS = 70


def check_address(typed):
    """Refuses an address the server may not open. Answers whether it is on the public internet."""
    info = address.check(typed)
    if not info.ok:
        raise Invalid(info.reason, {"field": "address"}, message_key=f"ai_settings.{info.reason}")
    if info.public and not typed.strip().lower().startswith("https://"):
        raise Invalid("not_https", {"field": "address"}, message_key="ai_settings.not_https")
    return info.public


def key_for(typed, key):
    """The stored key belongs to the stored address and goes nowhere else."""
    stored = config.get()
    return key or (stored["api_key"] if config.api_root(typed) == stored["base_url"] else "")


def key_for_connection(provider, typed, key, stored=None):
    """Use a saved connection's encrypted key only when both provider and normalized URL match."""
    if key:
        return key
    if stored is None:
        return ""
    same_provider = stored.provider == provider
    same_url = providers.normalize_base_url(provider, typed) == providers.normalize_base_url(
        stored.provider, stored.base_url
    )
    return stored.get_api_key() if (same_provider and same_url) else ""


def list_models(typed, key):
    public = check_address(typed)
    try:
        names = async_to_sync(client.models)(config.api_root(typed), key_for(typed, key))
    except client.AiError as error:
        problem = _problem(error)
        raise Invalid(problem, {"host": _host(typed)}, message_key=f"ai_settings.{problem}") from None
    return {"models": sorted(names), "warning": "public_address" if public else None}


def list_models_for(provider, typed, key="", stored=None):
    effective = providers.raw_address(provider, typed)
    public = check_address(effective)
    base_url = providers.normalize_base_url(provider, effective)
    api_key = key_for_connection(provider, effective, key, stored=stored)
    try:
        names = async_to_sync(client.models)(base_url, api_key, provider=provider)
    except client.AiError as error:
        problem = _problem(error)
        raise Invalid(problem, {"host": _host(effective)}, message_key=f"ai_settings.{problem}") from None
    return {"models": sorted(names), "warning": "public_address" if public else None}


def run(user, typed, key, model, first_word_seconds):
    """The events of one test: `waiting` with the place in line, `first_word` with the seconds, `done` with a report."""
    check_address(typed)
    settings = config.get() | {
        "enabled": True,
        "provider": PROVIDER_OPENAI_COMPATIBLE,
        "base_url": config.api_root(typed),
        "api_key": key_for(typed, key),
        "model": model,
        "first_word_seconds": first_word_seconds,
    }
    return _events(user, typed, settings)


def run_for_connection(user, *, provider, typed, key, model, first_word_seconds, stored=None, persist=False):
    """SSE test stream for any provider adapter. When `persist=True`, updates `stored`'s last_test_* fields."""
    effective = providers.raw_address(provider, typed)
    check_address(effective)
    settings = config.get() | {
        "enabled": True,
        "provider": provider,
        "base_url": providers.normalize_base_url(provider, effective),
        "api_key": key_for_connection(provider, effective, key, stored=stored),
        "model": model,
        "first_word_seconds": first_word_seconds,
    }
    return _events(user, effective, settings, connection=stored if persist else None)


async def _events(user, typed, settings, *, connection=None):
    async with aclosing(limits.wait_for_place(user.id, settings["parallel"])) as line:
        async for place in line:
            yield sse.event("waiting", {"position": place})

    report = {
        "address": typed,
        "model": settings["model"],
        "reachable": False,
        "model_found": None,
        "first_word_seconds": None,
        "words_per_second": None,
        "band": "unknown",
        "plan_seconds": None,
        "proposal_readable": None,
        "schema_ok": None,
        "context_tokens": None,
        "slots": None,
        "problem": None,
    }
    async with limits.held(user.id):
        try:
            report["model_found"] = await _offers(settings)
            report["reachable"] = True
            if report["model_found"] is False:
                report["problem"] = "model_missing"
            else:
                start, answer, first = time.monotonic(), "", None
                question = [{"role": "user", "content": QUESTION}]
                pieces = client.stream(question, max_tokens=ANSWER_TOKENS, settings=settings)
                async with aclosing(pieces):
                    async for piece in pieces:
                        if first is None:
                            first = time.monotonic()
                            report["first_word_seconds"] = round(first - start, 1)
                            yield sse.event("first_word", {"seconds": report["first_word_seconds"]})
                        answer += piece
                report |= speed(first - start, len(answer.split()), max(time.monotonic() - first, 0.1))
                report["proposal_readable"] = _is_readable(answer)
                if not report["proposal_readable"]:
                    report["problem"] = "unreadable"
                report["schema_ok"] = await _keeps_a_form(settings)
                report |= await client.properties(
                    settings["base_url"],
                    settings["api_key"],
                    provider=settings.get("provider", PROVIDER_OPENAI_COMPATIBLE),
                )
        except client.AiError as error:
            report["problem"] = _problem(error)
            # A refusal and a silence are signs of life too.
            report["reachable"] = report["reachable"] or error.code != "ai_unreachable"
    report["at"] = timezone.now().isoformat(timespec="seconds")
    if connection is not None:
        yield sse.event("done", await sync_to_async(_store_connection)(connection, report, user))
    else:
        yield sse.event("done", await sync_to_async(_store)(report, user))


def speed(first_word_seconds, words, seconds):
    """The part of a report that says how fast the model wrote `words` after its first one."""
    each_second = words / seconds
    return {
        "words_per_second": round(each_second, 1),
        "band": "fast" if each_second >= FAST else "usable" if each_second >= USABLE else "slow",
        "plan_seconds": round(first_word_seconds + PLAN_WORDS / each_second),
    }


async def _keeps_a_form(settings):
    """Whether an answer can be forced into a JSON schema. A failure here is no failure of the server."""
    question = [{"role": "user", "content": FORM_QUESTION}]
    settings = settings | {"last_test": {"schema_ok": True}}
    answer = ""
    try:
        async with aclosing(client.stream(question, FORM_TOKENS, schema=FORM, settings=settings)) as pieces:
            async for piece in pieces:
                answer += piece
        found = json.loads(answer)
    except (client.AiError, ValueError):
        return False
    return isinstance(found, dict) and isinstance(found.get("days"), int)


async def _offers(settings):
    """Whether the server has the model. None when it has no list to look in."""
    try:
        names = await client.models(
            settings["base_url"],
            settings["api_key"],
            provider=settings.get("provider", PROVIDER_OPENAI_COMPATIBLE),
        )
        return settings["model"] in names
    except client.AiError as error:
        if error.status in (None, 401, 403):
            raise
        return None


def _is_readable(answer):
    """Whether most of the three lines are what we asked for. One slip of a small model does no harm."""
    titles = 0
    for line in answer.splitlines():
        try:
            row = json.loads(line.strip().rstrip(","))
        except ValueError:
            continue
        titles += isinstance(row, dict) and isinstance(row.get("title"), str) and bool(row["title"].strip())
    return titles >= 2


def _problem(error):
    if error.status in (401, 403):
        return "key_refused"
    if error.status:
        return "not_an_ai_server"
    return {"ai_unreachable": "nobody_listens", "cut_short": "too_slow"}.get(error.code, "no_words")


def _host(typed):
    return urlsplit(typed).netloc


def _store(report, user):
    defaults = {"value": json.dumps(report), "category": "AI"}
    InstanceConfiguration.objects.update_or_create(key=config.LAST_TEST, defaults=defaults)
    return explained(report, i18n.locale_of(user))


def _store_connection(connection, report, user):
    problem = report.get("problem") or ""
    ok = not problem
    AIConnection.objects.filter(pk=connection.pk).update(
        last_test_ok=ok,
        last_test_at=timezone.now(),
        last_test_error=problem[:500],
        last_test_report=report,
    )
    return explained(report, i18n.locale_of(user))


def last_test(locale):
    """The report of the last test, as long as it is about the saved server and model."""
    report = config.get()["last_test"]
    return report and explained(report, locale)


def explained(report, locale):
    """The report with its problem in words, and how many short lines the model reads at once."""
    problem = report["problem"]
    names = {"host": _host(report["address"]), "model": report["model"]}
    explanation = i18n.t(f"ai_settings.{problem}", locale, **names) if problem else None
    return {**report, "explanation": explanation, "lines": sources.fit(report.get("context_tokens"))}


def refuse_public(typed, confirmed):
    if check_address(typed) and not confirmed:
        raise Conflict("public_address", {"host": _host(typed)}, message_key="ai_settings.public_address")
