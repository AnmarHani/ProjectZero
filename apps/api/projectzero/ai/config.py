# SPDX-License-Identifier: AGPL-3.0-only

"""The AI settings and per-capability routing. Read on every call so changes take effect at once."""

import json
from urllib.parse import urlsplit

from projectzero.ai.connection_models import (
    CAPABILITY_CHAT,
    CAPABILITY_TEXT,
    PROVIDER_OPENAI_COMPATIBLE,
    AICapabilityAssignment,
)
from projectzero.ai.providers import normalize_base_url, raw_address
from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data

DEFAULTS = {
    "LLM_ENABLED": "0",
    "LLM_BASE_URL": "",
    "LLM_CONTEXT_TOKENS": "4096",
    "LLM_PARALLEL": "1",
    "LLM_FIRST_WORD_SECONDS": "120",
    "LLM_PER_PERSON_HOURLY": "30",
    "LLM_ORG_DAILY": "0",
}
# Here a stored 0 means unlimited. Elsewhere it is no number that works, so the default counts.
CAN_BE_UNLIMITED = ("LLM_PER_PERSON_HOURLY", "LLM_ORG_DAILY")
LAST_TEST = "LLM_LAST_TEST"


def api_root(address):
    """The address people know is the one of the server's page; its API is below `/v1`."""
    address = address.strip().rstrip("/")
    return address if not address or urlsplit(address).path else f"{address}/v1"


def _limits():
    rows = InstanceConfiguration.objects.filter(key__startswith="LLM_").values_list("key", "value", "is_encrypted")
    stored = {key: decrypt_data(value) if encrypted else value for key, value, encrypted in rows}

    def number(key):
        value = stored.get(key) or ""
        return int(value) if value.isdecimal() and (int(value) or key in CAN_BE_UNLIMITED) else int(DEFAULTS[key])

    return stored, {
        "context_tokens": number("LLM_CONTEXT_TOKENS"),
        "parallel": number("LLM_PARALLEL"),
        "first_word_seconds": number("LLM_FIRST_WORD_SECONDS"),
        "per_person_hourly": number("LLM_PER_PERSON_HOURLY"),
        "organization_daily": number("LLM_ORG_DAILY"),
    }


def get():
    """Legacy single-server configuration dict. Kept exact for backwards compatibility."""
    stored, limits = _limits()
    address, model = stored.get("LLM_BASE_URL") or "", stored.get("LLM_MODEL") or ""
    report = json.loads(stored.get(LAST_TEST) or "null")
    if report and (api_root(report["address"]), report["model"]) != (api_root(address), model):
        report = None
    return {
        "enabled": stored.get("LLM_ENABLED") == "1" and bool(address and model),
        "address": address,
        "base_url": api_root(address),
        "model": model,
        "api_key": stored.get("LLM_API_KEY") or "",
        **limits,
        # What `check` found out, as long as it is about this server and model.
        "last_test": report,
    }


def _off(limits, *, allow_agentic=False, extra_instructions=""):
    return {
        "enabled": False,
        "provider": PROVIDER_OPENAI_COMPATIBLE,
        "address": "",
        "base_url": "",
        "model": "",
        "api_key": "",
        "is_external": False,
        "extra_instructions": extra_instructions,
        "allow_agentic": allow_agentic,
        "connection_id": None,
        "connection_name": "",
        **limits,
        "last_test": None,
    }


def for_capability(capability):
    """Resolved AI configuration for one capability (`chat`, `text`, `actions`, `dashboards`).

    Uses the assigned `AIConnection` when present. While no capability has an assignment yet,
    `chat` and `text` fall back to the legacy single-server `LLM_*` settings so existing callers
    and tests continue to work without changes.
    """
    _, limits = _limits()
    assignment = AICapabilityAssignment.objects.select_related("connection").filter(capability=capability).first()
    if assignment and assignment.connection_id:
        conn = assignment.connection
        effective_address = raw_address(conn.provider, conn.base_url)
        normalized = normalize_base_url(conn.provider, conn.base_url)
        report = conn.last_test_report
        if report and (
            normalize_base_url(conn.provider, report.get("address") or "") != normalized
            or report.get("model") != conn.model
        ):
            report = None
        return {
            "enabled": bool(normalized and conn.model),
            "provider": conn.provider,
            "address": effective_address,
            "base_url": normalized,
            "model": conn.model,
            "api_key": conn.get_api_key(),
            "is_external": conn.is_external,
            "extra_instructions": assignment.extra_instructions or "",
            "allow_agentic": assignment.allow_agentic if capability == CAPABILITY_CHAT else False,
            "connection_id": str(conn.id),
            "connection_name": conn.name,
            **limits,
            "last_test": report,
        }

    routing_active = AICapabilityAssignment.objects.filter(connection__isnull=False).exists()
    allow_agentic = (
        assignment.allow_agentic if (assignment and capability == CAPABILITY_CHAT) else capability == CAPABILITY_CHAT
    )
    extra_instructions = assignment.extra_instructions if assignment else ""
    if routing_active or capability not in (CAPABILITY_CHAT, CAPABILITY_TEXT):
        return _off(limits, allow_agentic=allow_agentic, extra_instructions=extra_instructions)

    legacy = get()
    return {
        **legacy,
        "provider": PROVIDER_OPENAI_COMPATIBLE,
        "is_external": False,
        "extra_instructions": extra_instructions,
        "allow_agentic": allow_agentic,
        "connection_id": None,
        "connection_name": "",
    }
