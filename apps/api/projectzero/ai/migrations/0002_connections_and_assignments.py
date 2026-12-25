# SPDX-License-Identifier: AGPL-3.0-only

import ipaddress
import json
import uuid
from datetime import datetime
from urllib.parse import urlsplit

import django.db.models.deletion
from django.db import migrations, models

from plane.license.utils.encryption import encrypt_data

CAPABILITIES = ("chat", "text", "actions", "dashboards")
DEFAULT_CONNECTION_NAME = "Default AI server"


def _looks_external(url):
    """Best-effort offline check without DNS resolution during migrations."""
    host = (urlsplit(url.strip()).hostname or "").strip().lower()
    if not host or host in ("localhost",):
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        # Single-label hostnames (Docker service names, LAN hosts) and `.local`/`.internal` stay internal.
        if "." not in host or host.endswith((".local", ".internal", ".lan", ".home", ".test")):
            return False
        return True


def _parse_iso(value):
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def migrate_existing_config(apps, schema_editor):
    AIConnection = apps.get_model("pz_ai", "AIConnection")
    AICapabilityAssignment = apps.get_model("pz_ai", "AICapabilityAssignment")
    InstanceConfiguration = apps.get_model("license", "InstanceConfiguration")

    rows = InstanceConfiguration.objects.filter(key__startswith="LLM_").values_list("key", "value", "is_encrypted")
    raw = {key: (value or "", bool(encrypted)) for key, value, encrypted in rows}

    def plain(key):
        return raw.get(key, ("", False))[0].strip()

    enabled = plain("LLM_ENABLED") == "1"
    address = plain("LLM_BASE_URL").rstrip("/")
    model = plain("LLM_MODEL")
    key_value, key_encrypted = raw.get("LLM_API_KEY", ("", True))

    created = None
    if address and model:
        last_test_ok = None
        last_test_at = None
        last_test_error = ""
        last_test_report = None
        try:
            report = json.loads(plain("LLM_LAST_TEST") or "null")
        except ValueError:
            report = None
        if isinstance(report, dict) and (report.get("address") or "").rstrip("/") == address and report.get("model") == model:
            problem = report.get("problem") or ""
            last_test_ok = not problem
            last_test_at = _parse_iso(report.get("at"))
            last_test_error = str(problem)[:500]
            last_test_report = report

        encrypted_key = ""
        if key_value:
            encrypted_key = key_value if key_encrypted else encrypt_data(key_value.strip())

        created = AIConnection.objects.create(
            id=uuid.uuid4(),
            name=DEFAULT_CONNECTION_NAME,
            provider="openai_compatible",
            base_url=address,
            api_key_encrypted=encrypted_key,
            model=model,
            is_external=_looks_external(address),
            last_test_ok=last_test_ok,
            last_test_at=last_test_at,
            last_test_error=last_test_error,
            last_test_report=last_test_report,
        )

    for capability in CAPABILITIES:
        assigned = created if (created and enabled and capability in ("chat", "text")) else None
        AICapabilityAssignment.objects.get_or_create(
            capability=capability,
            defaults={
                "id": uuid.uuid4(),
                "connection": assigned,
                "extra_instructions": "",
                "allow_agentic": capability == "chat",
            },
        )


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("pz_ai", "0001_runs"),
        ("license", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="AIConnection",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=120)),
                (
                    "provider",
                    models.CharField(
                        choices=[
                            ("openai_compatible", "openai_compatible"),
                            ("openai", "openai"),
                            ("anthropic", "anthropic"),
                            ("gemini", "gemini"),
                        ],
                        default="openai_compatible",
                        max_length=32,
                    ),
                ),
                ("base_url", models.CharField(blank=True, default="", max_length=500)),
                ("api_key_encrypted", models.TextField(blank=True, default="")),
                ("model", models.CharField(blank=True, default="", max_length=200)),
                ("is_external", models.BooleanField(default=False)),
                ("last_test_ok", models.BooleanField(default=None, null=True)),
                ("last_test_at", models.DateTimeField(default=None, null=True)),
                ("last_test_error", models.CharField(blank=True, default="", max_length=500)),
                ("last_test_report", models.JSONField(blank=True, default=None, null=True)),
            ],
            options={
                "db_table": "pz_ai_connection",
                "ordering": ("created_at", "id"),
            },
        ),
        migrations.CreateModel(
            name="AICapabilityAssignment",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "capability",
                    models.CharField(
                        choices=[
                            ("chat", "chat"),
                            ("text", "text"),
                            ("actions", "actions"),
                            ("dashboards", "dashboards"),
                        ],
                        max_length=32,
                        unique=True,
                    ),
                ),
                ("extra_instructions", models.TextField(blank=True, default="")),
                ("allow_agentic", models.BooleanField(default=False)),
                (
                    "connection",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="assignments",
                        to="pz_ai.aiconnection",
                    ),
                ),
            ],
            options={
                "db_table": "pz_ai_capability_assignment",
            },
        ),
        migrations.RunPython(migrate_existing_config, reverse_noop),
    ]
