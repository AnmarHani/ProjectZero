# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.groups import GroupMembersView, GroupsView, GroupView

od_urlpatterns = [
    od_path("groups/", GroupsView.as_view(), "groups"),
    od_path("groups/<uuid:group_id>/", GroupView.as_view(), "group"),
    od_path("groups/<uuid:group_id>/members/", GroupMembersView.as_view(), "group-members"),
]
