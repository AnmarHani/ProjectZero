# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.org_settings_views import OrgSettingsView
from projectzero.core.routing import pz_path

pz_urlpatterns = [pz_path("settings/organization/", OrgSettingsView.as_view(), "organization-settings")]
