# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.branding import IMAGES
from projectzero.core.routing import pz_path
from projectzero.core.views_branding import (
    BrandingFileView,
    BrandingPreviewView,
    BrandingSettingsView,
    HomeShortcutsView,
    PublicBrandingView,
)

pz_urlpatterns = [
    pz_path("branding/", PublicBrandingView.as_view(), "branding"),
    *(pz_path(f"branding/files/{kind}", BrandingFileView.as_view(kind=kind), f"branding-{kind}") for kind in IMAGES),
    pz_path("settings/branding/", BrandingSettingsView.as_view(), "branding-settings"),
    pz_path("settings/branding/preview/", BrandingPreviewView.as_view(), "branding-preview"),
    pz_path("home/shortcuts/", HomeShortcutsView.as_view(), "home-shortcuts"),
]
