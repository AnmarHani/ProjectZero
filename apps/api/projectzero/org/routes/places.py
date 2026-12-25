# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.places import PlacesView, ProjectKindView

pz_urlpatterns = [
    pz_path("places/", PlacesView.as_view(), "places"),
    pz_path("projects/<uuid:project_id>/kind/", ProjectKindView.as_view(), "project-kind"),
]
