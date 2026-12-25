# SPDX-License-Identifier: AGPL-3.0-only

"""The organization's log.

    audit.register_action("role.changed", "role", keys=("name", "permissions"))   # when the module is imported

    with transaction.atomic():
        role.save()
        audit.record("role.changed", actor=user, target_id=role.id, before={...}, after={...})

The entry and the change are written together or not at all. Keys name settings and IDs. Titles, answers, comments
and file names never belong here, because admins who read the log may not open the items.
"""

from typing import NamedTuple

from crum import get_current_request
from django.db import transaction

from projectzero.core import by_token
from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Invalid

# Nothing about a personal task is recorded. Even an entry without details would show that one exists.
NEVER_RECORDED = "personal_task"


class Action(NamedTuple):
    target_type: str
    keys: frozenset
    reason_required: bool


ACTIONS = {}


def register_action(action, target_type, keys=(), reason_required=False, secret_keys=()):
    if target_type == NEVER_RECORDED:
        raise ValueError(f"{action}: nothing about a personal task is recorded")
    if action in ACTIONS:
        raise ValueError(f"The action {action!r} is already registered")
    ACTIONS[action] = Action(target_type, frozenset(keys) - frozenset(secret_keys), reason_required)


def record(
    action,
    *,
    actor,
    target_id=None,
    target_ref=None,
    department_id=None,
    project_id=None,
    before=None,
    after=None,
    reason=None,
    private=False,
    ai_assisted=False,
    rule_id=None,
):
    """Write one entry in the caller's transaction. `actor` is None for a rule or the system."""
    if not transaction.get_connection().in_atomic_block:
        raise transaction.TransactionManagementError("Record inside the transaction that makes the change")
    target_type, keys, reason_required = ACTIONS[action]
    reason = (reason or "").strip()
    if reason_required and not reason:
        raise Invalid("reason_required")

    def allowed(values):
        return None if values is None else {key: value for key, value in values.items() if key in keys}

    request, via = get_current_request(), by_token.via()
    if via and actor and str(actor.id) != via["user"]:
        via = None  # A job of somebody else, such as an automation of theirs that this one set off.
    return AuditEntry.objects.create(
        action=action,
        target_type=target_type,
        target_id=str(target_id or ""),
        target_ref=target_ref or "",
        actor_id=actor.id if actor else None,
        actor_name=(actor.display_name or actor.full_name.strip() or actor.email) if actor else "",
        rule_id=rule_id,
        department_id=department_id,
        project_id=project_id,
        private=private,
        ai_assisted=ai_assisted or getattr(request, "pz_ai_assisted", False),
        via=via and {"id": via["id"], "name": via["name"]},
        ip=getattr(request, "pz_client_ip", None) or None,
        user_agent=request.headers.get("User-Agent", "")[:255] if request else "",
        before=allowed(before),
        after=allowed(after),
        reason=reason,
    )
