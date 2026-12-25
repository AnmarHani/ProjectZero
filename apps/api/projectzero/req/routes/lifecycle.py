# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req import team_commands
from projectzero.req.service import lifecycle, sharing, tasks
from projectzero.req.views.assigned_calendar import AssignedCalendarView
from projectzero.org.views.grants import Reason
from projectzero.req.views.lifecycle import CommandView, NewStatus, Priority, Resolver, Team, ToResolveView
from projectzero.req.views.tasks import Link, Task

COMMANDS = {
    "give-to-team": {"command": team_commands.give_to_team, "body": Team},
    "join": {"command": team_commands.join},
    "leave": {"command": team_commands.leave},
    "take": {"command": lifecycle.take},
    "release": {"command": lifecycle.release},
    "assign": {"command": lifecycle.assign, "body": Resolver},
    "priority": {"command": lifecycle.set_priority, "body": Priority},
    "status": {"command": lifecycle.transition, "body": NewStatus},
    "resolve": {"command": lifecycle.resolve},
    "confirm": {"command": lifecycle.confirm},
    "reopen": {"command": lifecycle.reopen},
    "share": {"command": sharing.share, "body": Reason},
    "unshare": {"command": sharing.unshare},
    "link-task": {"command": tasks.link, "body": Task},
    "unlink-task": {"command": tasks.unlink, "body": Link},
}

pz_urlpatterns = [
    pz_path("me/to-resolve/", ToResolveView.as_view(), "to-resolve"),
    pz_path("meetings/assigned/", AssignedCalendarView.as_view(), "assigned-calendar"),
    *(
        pz_path(f"requests/<uuid:request_id>/{name}/", CommandView.as_view(**given), f"request-{name}")
        for name, given in COMMANDS.items()
    ),
]
