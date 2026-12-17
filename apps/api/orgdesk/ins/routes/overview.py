# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.ins.views_overview import OverviewView

od_urlpatterns = [od_path("overview/", OverviewView.as_view(), "overview")]
