# SPDX-License-Identifier: AGPL-3.0-only

"""Plane's history of an item and of a person. Entries about a relation or a parent name another item, and here only to
those who can open it. An entry that adds a file of a field that the caller may not see is left out."""

from projectzero.core import hooks
from projectzero.core.permissions import PROJECT, PROJECT_READ
from projectzero.core.views import PzAPIView
from projectzero.org import access
from projectzero.org.access.plane_filters import hide_private_items
from projectzero.org.gate import project
from projectzero.org.gate.decisions import Decision
from plane.app.views import IssueActivityEndpoint, WorkspaceUserActivityEndpoint


class ItemActivityView(PzAPIView, IssueActivityEndpoint):
    access_rule = "custom"

    def initial(self, request, *args, **kwargs):
        # First, because Plane's own check answers "forbidden" where the project is closed.
        project.check(request, Decision("project"), kwargs)
        super().initial(request, *args, **kwargs)

    def get(self, request, slug, project_id, issue_id):
        response = super().get(request, slug=slug, project_id=project_id, issue_id=issue_id)
        if response.status_code == 200:
            hide_private_items(response.data, request.user)
            response.data = hooks.call("without_hidden_files", response.data, request.user, default=response.data)
        return response


class PersonActivityView(PzAPIView, WorkspaceUserActivityEndpoint):
    """What a person did, in the projects that the caller can open."""

    access_rule = "signed_in"

    def paginate(self, request, queryset, on_results, **kwargs):
        # An item's history may have entries that belong to the project of a related item, and Plane shows its name.
        readable = [place[PROJECT] for place in access.places_with(request.user.id, PROJECT_READ)]

        def results(rows):
            entries = on_results(rows)
            hide_private_items(entries, request.user)
            return hooks.call("without_hidden_files", entries, request.user, default=entries)

        return super().paginate(
            request=request, queryset=queryset.filter(project__in=readable), on_results=results, **kwargs
        )
