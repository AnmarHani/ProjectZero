# SPDX-License-Identifier: AGPL-3.0-only

"""The AI settings. They live in Plane's configuration table and are read on every call, so a change works at once."""

import json
from urllib.parse import urlsplit

from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data

DEFAULTS = {
    "LLM_ENABLED": "0",
    "LLM_BASE_URL": "",
    "LLM_CONTEXT_TOKENS": "4096",
    "LLM_PARALLEL": "1",
    "LLM_FIRST_WORD_SECONDS": "120",
    "LLM_PER_PERSON_HOURLY": "30",
}
LAST_TEST = "LLM_LAST_TEST"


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
        "context_tokens": number("LLM_CONTEXT_TOKENS"),
        "parallel": number("LLM_PARALLEL"),
        "first_word_seconds": number("LLM_FIRST_WORD_SECONDS"),
        "per_person_hourly": number("LLM_PER_PERSON_HOURLY"),
        # What `check` found out, as long as it is about this server and model.
        "last_test": report,
    }
