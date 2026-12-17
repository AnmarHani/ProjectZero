# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.health import Live, Ready
from orgdesk.core.routing import od_path

od_urlpatterns = [
    od_path("health/live", Live.as_view(), "od-health-live", returns_data=False),
    od_path("health/ready", Ready.as_view(), "od-health-ready", returns_data=False),
]
