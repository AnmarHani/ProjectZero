# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.overview import RequestsOverviewView

pz_urlpatterns = [pz_path("me/requests-overview/", RequestsOverviewView.as_view(), "requests-overview")]
