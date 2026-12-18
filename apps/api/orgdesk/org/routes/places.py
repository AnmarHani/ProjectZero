# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.places import PlacesView, ProjectKindView

od_urlpatterns = [
    od_path("places/", PlacesView.as_view(), "places"),
    od_path("projects/<uuid:project_id>/kind/", ProjectKindView.as_view(), "project-kind"),
]
