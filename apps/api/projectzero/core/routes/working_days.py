# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.calendar_views import WorkingDaysView
from projectzero.core.routing import pz_path

pz_urlpatterns = [pz_path("settings/working-days/", WorkingDaysView.as_view(), "working-days")]
