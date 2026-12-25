# SPDX-License-Identifier: AGPL-3.0-only

"""Service layer for multi-provider AI connections and per-capability routing."""

from collections import defaultdict

from django.db import transaction

from projectzero.ai import check, prompts, providers
from projectzero.ai.connection_models import (
    CAPABILITIES,
    CAPABILITY_CHAT,
    AICapabilityAssignment,
    AIConnection,
)
from projectzero.core import audit, hooks, i18n
from projectzero.core.errors import Conflict, Invalid, NotFound
from plane.license.models import InstanceConfiguration


audit.register_action(
    "ai.connection_created",
    "ai_connection",
    keys=("name", "provider", "base_url", "model", "is_external", "key_set"),
)
audit.register_action(
    "ai.connection_updated",
    "ai_connection",
    keys=("keys", "provider", "base_url", "model", "is_external", "key_set", "key_wiped"),
)
audit.register_action(
    "ai.connection_deleted",
    "ai_connection",
    keys=("provider", "model", "is_external", "capabilities"),
)
audit.register_action(
    "ai.type_updated",
    "instance",
    keys=("capability", "keys", "connection_id", "allow_agentic", "extra_instructions_set"),
)
audit.register_action(
    "ai.types_assigned_all",
    "instance",
    keys=("connection_id", "capabilities"),
)


hooks.register("ai_is_connected", lambda: AICapabilityAssignment.objects.exclude(connection=None).exists())


def ensure_assignments():
    """Ensure the four capability rows always exist."""
    existing = set(AICapabilityAssignment.objects.values_list("capability", flat=True))
    for capability in CAPABILITIES:
        if capability not in existing:
            AICapabilityAssignment.objects.get_or_create(
                capability=capability,
                defaults={"allow_agentic": capability == CAPABILITY_CHAT},
            )


def _sync_legacy_off_if_empty():
    """When all capability assignments are Off, switch off legacy `LLM_ENABLED` so fallback stays Off."""
    if not AICapabilityAssignment.objects.filter(connection__isnull=False).exists():
        InstanceConfiguration.objects.update_or_create(
            key="LLM_ENABLED",
            defaults={"value": "0", "category": "AI"},
        )


def usage_of(connection):
    """Which parts of the app this connection answers for."""
    capabilities = sorted(
        AICapabilityAssignment.objects.filter(connection=connection).values_list("capability", flat=True),
        key=lambda cap: CAPABILITIES.index(cap) if cap in CAPABILITIES else 99,
    )
    return {"capabilities": capabilities, "in_use": bool(capabilities)}


def _connection_summary(connection):
    if connection is None:
        return None
    return {
        "id": str(connection.id),
        "name": connection.name,
        "provider": connection.provider,
        "base_url": connection.base_url,
        "model": connection.model,
        "is_external": connection.is_external,
        "last_test_ok": connection.last_test_ok,
        "last_test_at": connection.last_test_at.isoformat() if connection.last_test_at else None,
        "last_test_error": connection.last_test_error,
    }


def serialize_connection(connection, locale, *, capabilities=None):
    if capabilities is None:
        capabilities = usage_of(connection)["capabilities"]
    report = connection.last_test_report
    explained = check.explained(report, locale) if isinstance(report, dict) and "problem" in report else None
    error_message = (
        i18n.t(
            f"ai_settings.{connection.last_test_error}",
            locale,
            host=check._host(connection.base_url),
            model=connection.model,
        )
        if connection.last_test_error and connection.last_test_error in i18n.catalogue(locale, "ai_settings")
        else (explained["explanation"] if explained else "")
    )
    return {
        "id": str(connection.id),
        "name": connection.name,
        "provider": connection.provider,
        "base_url": connection.base_url,
        "model": connection.model,
        "key_set": connection.has_api_key,
        "is_external": connection.is_external,
        "last_test_ok": connection.last_test_ok,
        "last_test_at": connection.last_test_at.isoformat() if connection.last_test_at else None,
        "last_test_error": connection.last_test_error,
        "last_test_message": error_message or "",
        "last_test_report": explained,
        "assigned_capabilities": capabilities,
        "created_at": connection.created_at.isoformat(),
        "updated_at": connection.updated_at.isoformat(),
    }


def get_connection(connection_id):
    connection = AIConnection.objects.filter(pk=connection_id).first()
    if connection is None:
        raise NotFound()
    return connection


def list_connections(locale):
    connections = list(AIConnection.objects.all().order_by("created_at", "id"))
    by_conn = defaultdict(list)
    for capability, conn_id in AICapabilityAssignment.objects.filter(connection__isnull=False).values_list(
        "capability", "connection_id"
    ):
        by_conn[conn_id].append(capability)
    return [
        serialize_connection(
            conn,
            locale,
            capabilities=sorted(
                by_conn.get(conn.id, []),
                key=lambda cap: CAPABILITIES.index(cap) if cap in CAPABILITIES else 99,
            ),
        )
        for conn in connections
    ]


def _effective_url(provider, raw_url):
    return providers.raw_address(provider, raw_url)


def create_connection(actor, data):
    provider = data["provider"]
    effective = _effective_url(provider, data.get("base_url", ""))
    if not effective:
        raise Invalid("not_http", {"field": "address"}, message_key="ai_settings.not_http")
    is_external = check.check_address(effective)
    if is_external and not data.get("confirm_public", False):
        raise Conflict("public_address", {"host": check._host(effective)}, message_key="ai_settings.public_address")
    api_key = (data.get("api_key") or "").strip()
    model = (data.get("model") or "").strip()
    name = (data.get("name") or "").strip()
    with transaction.atomic():
        connection = AIConnection(
            name=name,
            provider=provider,
            base_url=effective,
            model=model,
            is_external=is_external,
        )
        connection.set_api_key(api_key)
        connection.save()
        audit.record(
            "ai.connection_created",
            actor=actor,
            target_id=connection.id,
            after={
                "name": name,
                "provider": provider,
                "base_url": effective,
                "model": model,
                "is_external": is_external,
                "key_set": connection.has_api_key,
            },
        )
    return connection


def update_connection(actor, connection, data):
    provider = data.get("provider", connection.provider)
    raw_url = data["base_url"] if "base_url" in data else connection.base_url
    effective = _effective_url(provider, raw_url)
    if not effective:
        raise Invalid("not_http", {"field": "address"}, message_key="ai_settings.not_http")

    old_norm = providers.normalize_base_url(connection.provider, connection.base_url)
    new_norm = providers.normalize_base_url(provider, effective)
    provider_changed = provider != connection.provider
    url_changed = new_norm != old_norm
    raw_url_changed = effective != connection.base_url

    if url_changed or raw_url_changed or provider_changed:
        is_external = check.check_address(effective)
        if is_external and not data.get("confirm_public", False) and (url_changed or not connection.is_external):
            raise Conflict(
                "public_address",
                {"host": check._host(effective)},
                message_key="ai_settings.public_address",
            )
    else:
        is_external = connection.is_external

    before_meta = {
        "provider": connection.provider,
        "base_url": connection.base_url,
        "model": connection.model,
        "is_external": connection.is_external,
        "key_set": connection.has_api_key,
    }
    changed_keys = []
    key_wiped = False

    with transaction.atomic():
        if "name" in data:
            new_name = data["name"].strip()
            if new_name != connection.name:
                connection.name = new_name
                changed_keys.append("name")
        if provider_changed:
            connection.provider = provider
            changed_keys.append("provider")
        if raw_url_changed or url_changed:
            connection.base_url = effective
            changed_keys.append("base_url")
        if is_external != connection.is_external:
            connection.is_external = is_external
            changed_keys.append("is_external")
        if "model" in data:
            new_model = data["model"].strip()
            if new_model != connection.model:
                connection.model = new_model
                changed_keys.append("model")

        new_key = data.get("api_key")
        clear_key = data.get("clear_key", False)
        if (provider_changed or url_changed) and not new_key:
            if connection.has_api_key:
                connection.wipe_api_key()
                key_wiped = True
                changed_keys.append("api_key")
        elif clear_key:
            if connection.has_api_key:
                connection.wipe_api_key()
                key_wiped = True
                changed_keys.append("api_key")
        elif new_key is not None and new_key.strip():
            connection.set_api_key(new_key)
            changed_keys.append("api_key")

        if provider_changed or url_changed or "model" in changed_keys:
            connection.last_test_ok = None
            connection.last_test_at = None
            connection.last_test_error = ""
            connection.last_test_report = None

        if changed_keys:
            connection.save()
            audit.record(
                "ai.connection_updated",
                actor=actor,
                target_id=connection.id,
                before=before_meta,
                after={
                    "keys": sorted(changed_keys),
                    "provider": connection.provider,
                    "base_url": connection.base_url,
                    "model": connection.model,
                    "is_external": connection.is_external,
                    "key_set": connection.has_api_key,
                    "key_wiped": key_wiped,
                },
            )
    return connection


def delete_connection(actor, connection, *, force=False):
    usage = usage_of(connection)
    if usage["in_use"] and not force:
        raise Conflict(
            "connection_in_use",
            {"capabilities": usage["capabilities"]},
            message_key="ai_settings.connection_in_use",
        )
    with transaction.atomic():
        AICapabilityAssignment.objects.filter(connection=connection).update(connection=None)
        connection_id = connection.id
        before = {
            "provider": connection.provider,
            "model": connection.model,
            "is_external": connection.is_external,
            "capabilities": usage["capabilities"],
        }
        connection.delete()
        _sync_legacy_off_if_empty()
        audit.record("ai.connection_deleted", actor=actor, target_id=connection_id, before=before)
    return {"deleted": True, "unassigned_capabilities": usage["capabilities"]}


def list_types(locale):
    ensure_assignments()
    rows = {
        row.capability: row
        for row in AICapabilityAssignment.objects.select_related("connection").filter(capability__in=CAPABILITIES)
    }
    items = []
    for capability in CAPABILITIES:
        row = rows[capability]
        conn = row.connection
        items.append(
            {
                "capability": capability,
                "connection_id": str(conn.id) if conn else None,
                "connection": _connection_summary(conn),
                "enabled": bool(conn and providers.normalize_base_url(conn.provider, conn.base_url) and conn.model),
                "extra_instructions": row.extra_instructions or "",
                "allow_agentic": row.allow_agentic if capability == CAPABILITY_CHAT else False,
                "supports_agentic": capability == CAPABILITY_CHAT,
                "default_prompt": prompts.capability_prompt(capability, "", locale),
            }
        )
    return items


def update_type(actor, capability, data):
    if capability not in CAPABILITIES:
        raise NotFound()
    ensure_assignments()
    with transaction.atomic():
        row = AICapabilityAssignment.objects.select_for_update().get(capability=capability)
        before = {
            "capability": capability,
            "connection_id": str(row.connection_id) if row.connection_id else None,
            "allow_agentic": row.allow_agentic if capability == CAPABILITY_CHAT else False,
            "extra_instructions_set": bool((row.extra_instructions or "").strip()),
        }
        changed = []
        if "connection_id" in data:
            new_conn_id = data["connection_id"]
            if new_conn_id is None:
                if row.connection_id is not None:
                    row.connection = None
                    changed.append("connection_id")
            else:
                conn = AIConnection.objects.filter(pk=new_conn_id).first()
                if conn is None:
                    raise Invalid(
                        "connection_not_found",
                        {"field": "connection_id"},
                        message_key="ai_settings.connection_not_found",
                    )
                if row.connection_id != conn.id:
                    row.connection = conn
                    changed.append("connection_id")
        if "extra_instructions" in data:
            new_extra = (data["extra_instructions"] or "").strip()
            if new_extra != (row.extra_instructions or ""):
                row.extra_instructions = new_extra
                changed.append("extra_instructions")
        if "allow_agentic" in data and capability == CAPABILITY_CHAT:
            new_allow = bool(data["allow_agentic"])
            if new_allow != row.allow_agentic:
                row.allow_agentic = new_allow
                changed.append("allow_agentic")
        if changed:
            row.save()
            _sync_legacy_off_if_empty()
            # Never log `extra_instructions` text itself.
            audit.record(
                "ai.type_updated",
                actor=actor,
                before=before,
                after={
                    "capability": capability,
                    "keys": sorted(changed),
                    "connection_id": str(row.connection_id) if row.connection_id else None,
                    "allow_agentic": row.allow_agentic if capability == CAPABILITY_CHAT else False,
                    "extra_instructions_set": bool((row.extra_instructions or "").strip()),
                },
            )
    return row


def assign_all_types(actor, connection_id):
    ensure_assignments()
    conn = None
    if connection_id is not None:
        conn = AIConnection.objects.filter(pk=connection_id).first()
        if conn is None:
            raise Invalid(
                "connection_not_found", {"field": "connection_id"}, message_key="ai_settings.connection_not_found"
            )
    with transaction.atomic():
        AICapabilityAssignment.objects.filter(capability__in=CAPABILITIES).update(connection=conn)
        _sync_legacy_off_if_empty()
        audit.record(
            "ai.types_assigned_all",
            actor=actor,
            after={
                "connection_id": str(conn.id) if conn else None,
                "capabilities": list(CAPABILITIES),
            },
        )
