# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.items.views.calendly import CalendlyTestView, CalendlyView, MeetingSettingsView

od_urlpatterns = [
    od_path("settings/meetings/", MeetingSettingsView.as_view(), "meetings-settings"),
    od_path("settings/meetings/calendly/", CalendlyView.as_view(), "meetings-calendly"),
    od_path("settings/meetings/calendly/test/", CalendlyTestView.as_view(), "meetings-calendly-test"),
]
