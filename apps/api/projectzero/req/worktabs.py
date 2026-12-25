# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core import hooks, worktabs
from projectzero.items import team_work
from projectzero.org.models import TeamMember
from projectzero.req import rows, types
from plane.db.models import User


def _requests(user_id):
    """For whoever asked for something or could. The sidebar counts what waits for them."""
    mine = rows.mine(user_id)
    if not mine.exists() and not types.submittable_by(user_id).exists():
        return None
    return {"count": None, "sidebar": mine.filter(status__standard__in=rows.NEEDS_YOU).count()}


def _team_rows(user, issue_ids):
    from projectzero.req import team_commands

    return team_commands.own_rows(user, issue_ids)


def _teams(user_id):
    if not TeamMember.objects.filter(user_id=user_id).exists():
        return None
    groups = team_work.mine(User.objects.get(id=user_id))
    count = sum(not item["assignees"] for group in groups for item in group["items"])
    return {"count": count, "sidebar": 0}


hooks.register("team_request_rows", _team_rows)
hooks.register("my_teams_tab", _teams)
worktabs.register("my_teams", _teams)
worktabs.register("requests", _requests)
