# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The human Owner of the organization. Plane's workspace still belongs to its system account."""

from projectzero.core import audit, notify
from projectzero.core.errors import Conflict, NotFound, Refused
from projectzero.core.permissions import ORGANIZATION, ORG_ADMINS_MANAGE
from projectzero.org import audience, changes, grants, people, roles
from projectzero.org.access import read

ORG = {ORGANIZATION: True}
TRANSFERRED = "org.owner_transferred"
audit.register_action(TRANSFERRED, "person", keys=("owner",))
notify.register_kind(TRANSFERRED, needs_action=True, about_item=False, private=True)


def _live(key):
    return read.live_grants().filter(place_type=ORGANIZATION, role__key=key)


def current_id():
    return _live("owner").values_list("audience__entries__user_id", flat=True).first()


def _named(ch, key, user_id):
    named = audience.make([{"kind": "person", "id": user_id}])
    grants.give(ch, roles.builtin(key), named, ORG)


def initialize(ch, person):
    """Only for first setup. Running it after a transfer must not restore anyone's access."""
    if current_id() is None:
        _named(ch, "owner", person.id)


def transfer(actor, user_id, reason=None):
    with changes.change(actor, reason) as ch:
        # Check again under the change lock. A simultaneous transfer may have removed this right.
        if not read.can(actor.id, ORG_ADMINS_MANAGE, ORG) or current_id() != actor.id:
            raise Refused()
        target = people.active().select_for_update().filter(pk=user_id).first()
        if target is None:
            raise NotFound()
        return _replace(ch, target)


def recover(email):
    """For pz_transfer_owner on the server. No request or session can select this path."""
    with changes.change(None, "pz_transfer_owner") as ch:
        target = people.active().select_for_update().filter(email=email.strip().lower()).first()
        if target is None:
            raise NotFound()
        return _replace(ch, target)


def _replace(ch, target):
    previous = current_id()
    if previous == target.id:
        raise Conflict("already_owner", message_key="access.already_owner")
    if previous:
        grants._revoke(ch, _live("owner").get())
        if not _live("admin").filter(audience__entries__user_id=previous).exists():
            _named(ch, "admin", previous)

    # No redundant Admin grant. Everyone else named with the incoming Owner keeps their own rights.
    for grant in _live("admin").filter(audience__entries__user=target):
        grants._revoke(ch, grant)
        if others := audience.without(grant.audience, target.id):
            grants.give(ch, grant.role, others, ORG)
    _named(ch, "owner", target.id)
    ch.audit(TRANSFERRED, target_id=target.id, before={"owner": previous}, after={"owner": target.id})
    recipients = set(_live("admin").values_list("audience__entries__user_id", flat=True)) | {target.id}
    notify.send(
        TRANSFERRED,
        recipients,
        place=ORG,
        title_key="access.owner_notice_title",
        text_key="access.owner_notice_text",
        params={"name": target.display_name},
        open={"type": "settings", "page": "roles"},
    )
    return {"owner_id": target.id, "previous_owner_id": previous}
