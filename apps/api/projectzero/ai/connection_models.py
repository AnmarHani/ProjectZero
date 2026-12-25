# SPDX-License-Identifier: AGPL-3.0-only

"""Saved multi-provider AI connections and per-capability routing assignments.

API keys are encrypted at rest with Plane's encryption helper and are never returned to browsers.
"""

from django.db import models

from projectzero.core.models import PzModel
from plane.license.utils.encryption import decrypt_data, encrypt_data

PROVIDER_OPENAI_COMPATIBLE = "openai_compatible"
PROVIDER_OPENAI = "openai"
PROVIDER_ANTHROPIC = "anthropic"
PROVIDER_GEMINI = "gemini"

PROVIDERS = (
    PROVIDER_OPENAI_COMPATIBLE,
    PROVIDER_OPENAI,
    PROVIDER_ANTHROPIC,
    PROVIDER_GEMINI,
)
PROVIDER_CHOICES = [(name, name) for name in PROVIDERS]

DEFAULT_BASE_URLS = {
    PROVIDER_OPENAI_COMPATIBLE: "",
    PROVIDER_OPENAI: "https://api.openai.com/v1",
    PROVIDER_ANTHROPIC: "https://api.anthropic.com",
    PROVIDER_GEMINI: "https://generativelanguage.googleapis.com",
}

CAPABILITY_CHAT = "chat"
CAPABILITY_TEXT = "text"
CAPABILITY_ACTIONS = "actions"
CAPABILITY_DASHBOARDS = "dashboards"

CAPABILITIES = (
    CAPABILITY_CHAT,
    CAPABILITY_TEXT,
    CAPABILITY_ACTIONS,
    CAPABILITY_DASHBOARDS,
)
CAPABILITY_CHOICES = [(name, name) for name in CAPABILITIES]


class AIConnection(PzModel):
    name = models.CharField(max_length=120)
    provider = models.CharField(max_length=32, choices=PROVIDER_CHOICES, default=PROVIDER_OPENAI_COMPATIBLE)
    base_url = models.CharField(max_length=500, blank=True, default="")
    api_key_encrypted = models.TextField(blank=True, default="")
    model = models.CharField(max_length=200, blank=True, default="")
    is_external = models.BooleanField(default=False)
    last_test_ok = models.BooleanField(null=True, default=None)
    last_test_at = models.DateTimeField(null=True, default=None)
    last_test_error = models.CharField(max_length=500, blank=True, default="")
    last_test_report = models.JSONField(null=True, blank=True, default=None)

    class Meta:
        db_table = "pz_ai_connection"
        ordering = ("created_at", "id")

    @property
    def has_api_key(self):
        return bool(self.api_key_encrypted)

    def get_api_key(self):
        if not self.api_key_encrypted:
            return ""
        try:
            return decrypt_data(self.api_key_encrypted) or ""
        except Exception:
            return ""

    def set_api_key(self, raw_key):
        raw_key = (raw_key or "").strip()
        self.api_key_encrypted = encrypt_data(raw_key) if raw_key else ""

    def wipe_api_key(self):
        self.api_key_encrypted = ""


class AICapabilityAssignment(PzModel):
    capability = models.CharField(max_length=32, unique=True, choices=CAPABILITY_CHOICES)
    connection = models.ForeignKey(
        AIConnection,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments",
    )
    extra_instructions = models.TextField(blank=True, default="")
    allow_agentic = models.BooleanField(default=False)

    class Meta:
        db_table = "pz_ai_capability_assignment"
