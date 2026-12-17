# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.req.service import lifecycle
from orgdesk.req.views.lifecycle import CommandView, NewStatus, Priority, Resolver, ToResolveView

COMMANDS = {
    "take": {"command": lifecycle.take},
    "release": {"command": lifecycle.release},
    "assign": {"command": lifecycle.assign, "body": Resolver},
    "priority": {"command": lifecycle.set_priority, "body": Priority},
    "status": {"command": lifecycle.transition, "body": NewStatus},
    "resolve": {"command": lifecycle.resolve},
    "confirm": {"command": lifecycle.confirm},
    "reopen": {"command": lifecycle.reopen},
}

od_urlpatterns = [
    od_path("me/to-resolve/", ToResolveView.as_view(), "to-resolve"),
    *(
        od_path(f"requests/<uuid:request_id>/{name}/", CommandView.as_view(**given), f"request-{name}")
        for name, given in COMMANDS.items()
    ),
]
