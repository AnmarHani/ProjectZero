# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.calendar_views import WorkingDaysView
from orgdesk.core.routing import od_path

od_urlpatterns = [od_path("settings/working-days/", WorkingDaysView.as_view(), "working-days")]
