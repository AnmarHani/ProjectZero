# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views.calendly import (
    CalendlyTestView,
    CalendlyView,
    EventTypesView,
    LinkView,
    MeetingSettingsView,
    ReadNowView,
)

pz_urlpatterns = [
    pz_path("settings/meetings/", MeetingSettingsView.as_view(), "meetings-settings"),
    pz_path("settings/meetings/calendly/", CalendlyView.as_view(), "meetings-calendly"),
    pz_path("settings/meetings/calendly/test/", CalendlyTestView.as_view(), "meetings-calendly-test"),
    pz_path("settings/meetings/calendly/event-types/", EventTypesView.as_view(), "meetings-calendly-event-types"),
    pz_path("settings/meetings/calendly/links/", LinkView.as_view(), "meetings-calendly-links"),
    pz_path("settings/meetings/calendly/read-now/", ReadNowView.as_view(), "meetings-calendly-read-now"),
]
