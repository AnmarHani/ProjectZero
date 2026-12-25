# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.health import Live, Ready
from projectzero.core.routing import pz_path

pz_urlpatterns = [
    pz_path("health/live", Live.as_view(), "pz-health-live", returns_data=False),
    pz_path("health/ready", Ready.as_view(), "pz-health-ready", returns_data=False),
]
