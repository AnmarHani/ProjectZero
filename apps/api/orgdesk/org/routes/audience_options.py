# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.audience_options import AudienceOptionsView

od_urlpatterns = [od_path("audience-options/", AudienceOptionsView.as_view(), "audience-options")]
