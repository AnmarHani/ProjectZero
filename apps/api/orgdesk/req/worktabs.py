# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core import worktabs
from orgdesk.req import rows, types


def _requests(user_id):
    """For whoever asked for something or could. The sidebar counts what waits for them."""
    mine = rows.mine(user_id)
    if not mine.exists() and not types.submittable_by(user_id).exists():
        return None
    return {"count": None, "sidebar": mine.filter(status__standard__in=rows.NEEDS_YOU).count()}


worktabs.register("requests", _requests)
