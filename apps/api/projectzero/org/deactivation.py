# SPDX-License-Identifier: AGPL-3.0-only

"""Closing the account of somebody who leaves, and opening it again.

The account, the grants and the memberships stay as rows, so the record of their work stays too. That the organization
keeps an org admin and every department a manager is seen to by `access.managers` at the end of each change.
"""

from projectzero.core import audit, jobs
from projectzero.core.errors import Conflict
from projectzero.org.access import ownership
from projectzero.org.tokens import service as tokens
from plane.db.models.session import Session
from plane.license.models import InstanceAdmin

TOTALS = ("open_requests", "pending_approvals")

_counters, _follow_ups = [], {}

audit.register_action("person.deactivation_previewed", "person")
audit.register_action("person.deactivated", "person")
audit.register_action("person.reactivated", "person")


def register_counter(fn):
    """`fn(user_id)` says how much depends on a person, as a number for some of `TOTALS`."""
    _counters.append(fn)
    return fn


def register_follow_up(fn):
    """`fn(user_id)` runs as a job of its own after a person was deactivated."""
    _follow_ups[f"{fn.__module__}.{fn.__qualname__}"] = fn
    return fn


def totals(user_id):
    """Two numbers and no more. A name beside a department or a type of request would tell who asked for what."""
    found = [fn(user_id) for fn in _counters]
    return {name: sum(one.get(name, 0) for one in found) for name in TOTALS}


def preview(ch, user):
    ch.audit("person.deactivation_previewed", target_id=user.id)
    return totals(user.id)


def deactivate(ch, user):
    """End the sessions, the access tokens and the access of a person. Nothing happens to somebody who is already
    deactivated."""
    if not user.is_active:
        return
    if user.id == ownership.current_id():
        raise Conflict("owner_active", message_key="access.owner_active")
    if user == ch.actor:
        raise Conflict("own_account", message_key="people.own_account")
    console = InstanceAdmin.objects.filter(user__is_active=True)
    if console.filter(user=user).exists() and not console.exclude(user=user).exists():
        raise Conflict("last_console_account", message_key="people.last_console_account")

    user.is_active = False
    # Without it, Plane takes the account for one that was never used and opens it at the next sign-in.
    user.last_logout_time = ch.started_at
    user.save(update_fields=["is_active", "last_logout_time"])
    _save(ch, user, deactivated_at=ch.started_at)
    Session.objects.filter(user_id=str(user.id)).delete()
    tokens.revoke_all(user, ch.actor)
    ch.audit("person.deactivated", target_id=user.id)
    for name in _follow_ups:
        jobs.enqueue("org.person_left", {"user": str(user.id), "do": name})


def reactivate(ch, user):
    """Open the account again, with whatever their grants, teams and departments give them today."""
    if user.is_active:
        return
    user.is_active = True
    user.save(update_fields=["is_active"])
    _save(ch, user, deactivated_at=None)
    ch.audit("person.reactivated", target_id=user.id)


def _save(ch, user, deactivated_at):
    person = user.pz_person
    person.deactivated_at = deactivated_at
    person.save(update_fields=["deactivated_at", "updated_at"])
    ch.affected_users.add(user.id)


@jobs.handler("org.person_left")
def _follow_up(payload):
    _follow_ups[payload["do"]](payload["user"])
