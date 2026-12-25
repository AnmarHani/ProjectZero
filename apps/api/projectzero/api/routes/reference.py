# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.api.views import ReferenceView
from projectzero.core.routing import pz_path

pz_urlpatterns = [
    pz_path("api-reference/", ReferenceView.as_view(), "api-reference", returns_data=False),
]
