# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.org_settings_views import OrgSettingsView
from orgdesk.core.routing import od_path

od_urlpatterns = [od_path("settings/organization/", OrgSettingsView.as_view(), "organization-settings")]
