# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.branding import IMAGES
from orgdesk.core.routing import od_path
from orgdesk.core.views_branding import (
    BrandingFileView,
    BrandingPreviewView,
    BrandingSettingsView,
    HomeShortcutsView,
    PublicBrandingView,
)

od_urlpatterns = [
    od_path("branding/", PublicBrandingView.as_view(), "branding"),
    *(od_path(f"branding/files/{kind}", BrandingFileView.as_view(kind=kind), f"branding-{kind}") for kind in IMAGES),
    od_path("settings/branding/", BrandingSettingsView.as_view(), "branding-settings"),
    od_path("settings/branding/preview/", BrandingPreviewView.as_view(), "branding-preview"),
    od_path("home/shortcuts/", HomeShortcutsView.as_view(), "home-shortcuts"),
]
