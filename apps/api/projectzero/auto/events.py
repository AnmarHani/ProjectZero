# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Match request events and committed item changes to enabled rules."""

from contextlib import contextmanager
from contextvars import ContextVar

from projectzero.auto import registry
from projectzero.core import jobs
from projectzero.core.permissions import DEPARTMENT, PROJECT
from projectzero.items import changes
from projectzero.items.imports.work import is_quiet
from projectzero.org.access import places
from plane.db.models import Issue

FIELDS = frozenset({"priority", "start_date", "target_date", "assignees", "labels"})
EVENT_LIMIT = 200
_next = ContextVar("automation_next", default=None)


@contextmanager
def reaction(chain_id, depth):
    """Request commands can emit their own events before this transaction commits."""
    token = _next.set((chain_id, depth + 1))
    try:
        yield
    finally:
        _next.reset(token)


def project_items():
    """Only published, active work items in projects or lists, never requests or intake."""
    return Issue.issue_objects.filter(project__in=places.projects())


def matches(trigger, kind, detail):
    if trigger.get("kind") != kind:
        return False
    if trigger.get("type") and trigger["type"] != detail.get("type"):
        return False
    if kind == "request_status_changed":
        return trigger.get("to") is None or detail.get("to") in trigger["to"]
    if kind == "created" or kind in {
        "request_submitted",
        "request_approved",
        "request_rejected",
        "request_resolved",
        "request_reopened",
    }:
        return True
    if kind == "field_changed":
        return trigger.get("key") == detail.get("key")
    if kind == "status_changed":
        return all(trigger.get(edge) is None or detail.get(edge) in trigger[edge] for edge in ("from", "to"))
    return False


def emit(place, kind, issue_id, detail, *, chain=None):
    """Queue jobs for one event. `chain` holds `(chain_id, depth)` for its next actions."""
    from projectzero.auto import rules
    from projectzero.auto.flow import triggers

    current = jobs.current_job()
    change = current and current.kind == changes.KIND
    occasion = f"change:{current.id}" if change else None
    if PROJECT in place:
        since = current.created_at if change else None
        about = {"chain": chain, "occasion": occasion, "since": since}
        triggers.task_changed(kind, place[PROJECT], issue_id, detail, **about)
    chain_id, depth = chain or _next.get() or (None, 0)
    found = rules.for_place(place, kind)
    if change:
        found = found.filter(updated_at__lte=current.created_at)
    for rule in found.order_by("id")[:EVENT_LIMIT]:
        if not matches(rule.trigger, kind, detail):
            continue
        # Submission precedes routing in the same transaction. Check its visibility after routing has finished.
        if DEPARTMENT in place and kind != "request_submitted":
            if not registry.requests.rows(rule, rule.author_id).filter(pk=issue_id).exists():
                continue
        if DEPARTMENT in place and kind == "field_changed" and not rules.shows_its_parts(rule.author_id, rule, {}):
            continue
        from projectzero.auto.engine import enqueue

        enqueue(rule, issue_id, occasion=occasion, chain_id=chain_id, depth=depth, event={"kind": kind, **detail})


@changes.listen
def after_item_change(change):
    if change.deleted or is_quiet(change):
        return
    item = project_items().filter(pk=change.issue_id).values("project_id", "state_id").first()
    if not item:
        if registry.requests and (change.fields or change.columns & FIELDS):
            registry.requests.field_events(change)
        return
    place = {PROJECT: item["project_id"]}
    chain = None if change.by_person else (change.chain_id, change.depth + 1)
    if change.created:
        emit(place, "created", change.issue_id, {}, chain=chain)
    if "state_id" in change.columns:
        old = change.old_state_id
        new = item["state_id"]
        if old is None or old != new:
            detail = {"from": str(old) if old else None, "to": str(new) if new else None}
            emit(place, "status_changed", change.issue_id, detail, chain=chain)
    keys = (change.columns & FIELDS) | {f"customproperty_{field_id}" for field_id in change.fields}
    for key in sorted(keys):
        emit(place, "field_changed", change.issue_id, {"key": key}, chain=chain)
