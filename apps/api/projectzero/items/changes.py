# SPDX-License-Identifier: AGPL-3.0-only

"""Every change of a work item, reported once, normally within seconds.

Plane's views raise no event we could listen to, so a database trigger (`core/sql/change_trigger.sql`) writes one
waiting job per changed item, in the same transaction as the change. It sees Plane's views, its `bulk_update` paths,
its background tasks and our own services alike, so a change is never reported twice. Formula recalculation and
automation listen here:

    @changes.listen
    def recalculate(change):
        if change.columns & {"start_date", "target_date"} or change.fields: ...

A listener can run twice for one change, for example after a restart or when another listener failed, so a second
run must do no harm. It is given IDs and column names only, never content, and reads what it needs with the access
of whoever it acts for.

A change made by an automation rule carries its chain, so that a chain can be stopped at depth 10 and the changes
of two chains are never merged:

    with transaction.atomic(), changes.chain(chain_id, depth + 1, rule.id):
        ...

What is written because of a change goes with it: `Change.chain` and `current` name the chain as text, and `carry_on`
takes that up again in a listener or a job.
"""

import uuid
from contextlib import contextmanager
from dataclasses import dataclass

from django.db import connection, transaction

from projectzero.core import jobs

KIND = "items.changed"
SETTING = "projectzero.chain"
FIELD = "field:"

_listeners = []


@dataclass(frozen=True)
class Change:
    """What changed on one work item since its last report."""

    issue_id: uuid.UUID
    # Plane's columns of `issues` that changed, "assignees", "labels", and "field:<id>" for each custom value.
    columns: frozenset
    created: bool
    deleted: bool
    chain_id: uuid.UUID | None
    depth: int
    rule_id: uuid.UUID | None
    old_state_id: uuid.UUID | None = None

    @property
    def fields(self):
        """The custom fields whose values changed."""
        return frozenset(uuid.UUID(name[len(FIELD) :]) for name in self.columns if name.startswith(FIELD))

    @property
    def by_person(self):
        """Made by a person, not by an automation rule: such a change starts a new chain at depth 0."""
        return self.chain_id is None

    @property
    def chain(self):
        """For `carry_on`. Empty for a change made by a person."""
        return "" if self.by_person else named(self.chain_id, self.depth, self.rule_id)

    @classmethod
    def from_payload(cls, payload):
        def optional_id(key):
            return uuid.UUID(payload[key]) if payload.get(key) else None

        return cls(
            issue_id=uuid.UUID(payload["issue"]),
            columns=frozenset(payload.get("columns") or ()),
            created=bool(payload.get("created")),
            deleted=bool(payload.get("deleted")),
            chain_id=optional_id("chain"),
            depth=int(payload.get("depth") or 0),
            rule_id=optional_id("rule"),
            old_state_id=optional_id("old_state_id"),
        )


def listen(fn):
    """Call `fn(change)` for every reported change. Listeners run in the order they were registered."""
    if fn not in _listeners:
        _listeners.append(fn)
    return fn


def stop_listening(fn):
    if fn in _listeners:
        _listeners.remove(fn)


def only_listener(fn, *others):
    """Only consume the shared feed when every registered listener is handled by this worker."""
    return set(_listeners) == {fn, *others}


@jobs.handler(KIND)
def report(payload):
    change = Change.from_payload(payload)
    for fn in list(_listeners):
        fn(change)


def named(chain_id, depth=0, rule_id=None):
    return f"{uuid.UUID(str(chain_id))}:{int(depth)}:{uuid.UUID(str(rule_id)) if rule_id else ''}"


def current():
    """The chain that a change made now would carry. Empty for a person's."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting(%s, true)", [SETTING])
        return cursor.fetchone()[0] or ""


@contextmanager
def carry_on(name):
    """One transaction whose changes belong to the chain of this name, or to a person when it is empty."""
    with transaction.atomic():
        if not name:
            yield
            return
        chain_id, depth, rule_id = name.split(":")
        # The savepoint inside keeps the connection usable for the end of the chain when a query fails.
        with chain(chain_id, int(depth), rule_id or None), transaction.atomic():
            yield


@contextmanager
def chain(chain_id, depth, rule_id=None):
    """Changes made inside carry this automation chain. Must be used inside a transaction."""
    if not connection.in_atomic_block:
        raise RuntimeError("changes.chain() needs a transaction: the setting holds until it ends")
    if depth < 0:
        raise ValueError("A chain's depth is 0 or more")
    value = named(chain_id, depth, rule_id)
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting(%s, true), set_config(%s, %s, true)", [SETTING, SETTING, value])
        before = cursor.fetchone()[0] or ""
    try:
        yield
    finally:
        # A transaction that has to be rolled back takes the setting with it, and another query would hide its error.
        if not connection.needs_rollback:
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config(%s, %s, true)", [SETTING, before])
