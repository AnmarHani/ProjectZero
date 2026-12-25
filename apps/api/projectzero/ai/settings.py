# SPDX-License-Identifier: AGPL-3.0-only

"""What an org admin sets about the AI server. The key is written and never shown."""

from projectzero.ai import advice, check, config, limits
from projectzero.core import audit, secrets
from projectzero.core.errors import Conflict

KEYS = {
    "enabled": "LLM_ENABLED",
    "address": "LLM_BASE_URL",
    "key": "LLM_API_KEY",
    "model": "LLM_MODEL",
    "context_tokens": "LLM_CONTEXT_TOKENS",
    "parallel": "LLM_PARALLEL",
    "first_word_seconds": "LLM_FIRST_WORD_SECONDS",
    "per_person_hourly": "LLM_PER_PERSON_HOURLY",
    "organization_daily": "LLM_ORG_DAILY",
}
SHOWN = [name for name in KEYS if name != "key"]

audit.register_action("ai.settings_changed", "instance", keys=("keys", *(KEYS[name] for name in SHOWN)))


def shown(locale):
    stored, used = config.get(), limits.used_today()
    return {
        **{name: stored[name] for name in SHOWN},
        "key_set": secrets.is_set(KEYS["key"]),
        "last_test": check.last_test(locale),
        "organization_used": used,
        "recommended": advice.recommended(used),
        "memory": advice.memory(),
    }


def save(actor, values, confirm_public=False):
    """What is left out stays as it is. Another address deletes the stored key."""
    stored = config.get()
    if "address" in values:
        values["address"] = values["address"].strip().rstrip("/")
        if values["address"] and values["address"] != stored["address"]:
            check.refuse_public(values["address"], confirm_public)
    after = stored | values
    if after["enabled"] and not (after["address"] and after["model"]):
        raise Conflict("ai_incomplete", message_key="ai_settings.ai_incomplete")
    texts = {KEYS[name]: str(int(value) if isinstance(value, bool) else value) for name, value in values.items()}
    secrets.set_values(actor, texts, action="ai.settings_changed")
