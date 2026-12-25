# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.ins.views_overview import OverviewView

pz_urlpatterns = [pz_path("overview/", OverviewView.as_view(), "overview")]
