# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.mail.views import EmailFailuresView, EmailRetryView, EmailSettingsView, EmailTestView
from orgdesk.core.routing import od_path

EMAIL = "settings/email/"

od_urlpatterns = [
    od_path(EMAIL, EmailSettingsView.as_view(), "email-settings"),
    od_path(EMAIL + "test/", EmailTestView.as_view(), "email-test", returns_data=False),
    od_path(EMAIL + "failures/", EmailFailuresView.as_view(), "email-failures"),
    od_path(EMAIL + "failures/retry-all/", EmailRetryView.as_view(), "email-retry-all", returns_data=False),
    od_path(EMAIL + "failures/<uuid:email_id>/retry/", EmailRetryView.as_view(), "email-retry", returns_data=False),
]
