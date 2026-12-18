# SPDX-License-Identifier: AGPL-3.0-only

"""Who may do what where. Nothing else reads the grants.

    access.can(user.id, "project.manage", {"project": project.id})

Access comes from grants alone, and whatever is unknown gives none.
"""

from orgdesk.org.access import scoped
from orgdesk.org.access.read import (
    can,
    can_open,
    everything,
    held,
    holders,
    permissions,
    places_with,
    readable,
    register_queue_rule,
    roles_at,
    tier,
    visible_issue_ids,
)

__all__ = [
    "can",
    "can_open",
    "everything",
    "held",
    "holders",
    "permissions",
    "places_with",
    "readable",
    "register_queue_rule",
    "roles_at",
    "scoped",
    "tier",
    "visible_issue_ids",
]
