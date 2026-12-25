# SPDX-License-Identifier: AGPL-3.0-only

"""Who may do what where. Nothing else reads the grants.

    access.can(user.id, "project.manage", {"project": project.id})

Access comes from grants alone, and whatever is unknown gives none.
"""

from projectzero.org.access import scoped
from projectzero.org.access.read import (
    anywhere_in,
    can,
    can_open,
    everything,
    held,
    holders,
    permissions,
    places_with,
    reached_by,
    readable,
    register_queue_rule,
    roles_at,
    roles_within,
    tier,
    types_with,
    visible_issue_ids,
    whole,
)

__all__ = [
    "anywhere_in",
    "can",
    "can_open",
    "everything",
    "held",
    "holders",
    "permissions",
    "places_with",
    "reached_by",
    "readable",
    "register_queue_rule",
    "roles_at",
    "roles_within",
    "scoped",
    "tier",
    "types_with",
    "visible_issue_ids",
    "whole",
]
