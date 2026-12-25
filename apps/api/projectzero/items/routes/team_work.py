# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.items.views.team_work import MyTeamWorkView, TeamCommandView, TeamOptionsView, TeamView

ITEM = "items/<uuid:issue_id>/team/"

pz_urlpatterns = [
    pz_path("items/team-options/", TeamOptionsView.as_view(), "item-team-options"),
    pz_path(ITEM, TeamView.as_view(), "item-team"),
    *(
        pz_path(ITEM + command + "/", TeamCommandView.as_view(command=command), "item-team-" + command)
        for command in ("take", "join", "leave")
    ),
    pz_path("me/team-work/", MyTeamWorkView.as_view(), "my-team-work"),
]
