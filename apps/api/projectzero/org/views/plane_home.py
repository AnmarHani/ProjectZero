# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core import home_widgets
from projectzero.core.views import PzAPIView
from projectzero.org.workspace import the_workspace
from plane.app.views.workspace.home import WorkspaceHomePreferenceViewSet


class HomePreferencesView(PzAPIView, WorkspaceHomePreferenceViewSet):
    """Plane's list of Home widgets with ours among them."""

    access_rule = "self"
    http_method_names = ["get"]  # a change goes to the address of one widget

    def get(self, request, slug):
        hidden = home_widgets.add_missing(request.user, the_workspace())
        response = super().get(request, slug=slug)
        response.data = [row for row in response.data if row["key"] not in hidden]
        return response
