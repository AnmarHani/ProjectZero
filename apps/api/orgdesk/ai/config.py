# SPDX-License-Identifier: AGPL-3.0-only

"""The AI settings. They live in Plane's configuration table and are read on every call, so a change works at once."""

from urllib.parse import urlsplit

from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data

# Plane creates LLM_MODEL and LLM_API_KEY. Its settings endpoint only changes keys that exist, so we create ours.
DEFAULTS = {
    "LLM_ENABLED": "0",
    "LLM_BASE_URL": "",
    "LLM_CONTEXT_TOKENS": "4096",
    "LLM_PARALLEL": "1",
}


def ensure_keys(**kwargs):
    for key, value in DEFAULTS.items():
        InstanceConfiguration.objects.get_or_create(key=key, defaults={"value": value, "category": "AI"})


def api_root(address):
    """The address people know is the one of the server's page; its API is below `/v1`."""
    address = address.strip().rstrip("/")
    return address if not address or urlsplit(address).path else f"{address}/v1"


def get():
    rows = InstanceConfiguration.objects.filter(key__startswith="LLM_").values_list("key", "value", "is_encrypted")
    stored = {key: decrypt_data(value) if encrypted else value for key, value, encrypted in rows}

    def number(key):
        value = stored.get(key) or ""
        return int(value) if value.isdecimal() and int(value) else int(DEFAULTS[key])

    base_url, model = api_root(stored.get("LLM_BASE_URL") or ""), stored.get("LLM_MODEL") or ""
    return {
        "enabled": stored.get("LLM_ENABLED") == "1" and bool(base_url and model),
        "base_url": base_url,
        "model": model,
        "api_key": stored.get("LLM_API_KEY") or "",
        "context_tokens": number("LLM_CONTEXT_TOKENS"),
        "parallel": number("LLM_PARALLEL"),
    }
