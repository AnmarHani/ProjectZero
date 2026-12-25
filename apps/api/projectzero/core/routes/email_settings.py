# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.mail.views import (
    EmailFailuresView,
    EmailKindsView,
    EmailRetryView,
    EmailSettingsView,
    EmailTestView,
)
from projectzero.core.routing import pz_path

EMAIL = "settings/email/"

pz_urlpatterns = [
    pz_path(EMAIL, EmailSettingsView.as_view(), "email-settings"),
    pz_path(EMAIL + "kinds/", EmailKindsView.as_view(), "email-kinds"),
    pz_path(EMAIL + "test/", EmailTestView.as_view(), "email-test", returns_data=False),
    pz_path(EMAIL + "failures/", EmailFailuresView.as_view(), "email-failures"),
    pz_path(EMAIL + "failures/retry-all/", EmailRetryView.as_view(), "email-retry-all", returns_data=False),
    pz_path(EMAIL + "failures/<uuid:email_id>/retry/", EmailRetryView.as_view(), "email-retry", returns_data=False),
]
