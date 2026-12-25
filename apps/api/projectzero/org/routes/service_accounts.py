# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.service_accounts import (
    PauseServiceAccountView,
    ResumeServiceAccountView,
    RotateServiceAccountTokenView,
    ServiceAccountNamesView,
    ServiceAccountPictureView,
    ServiceAccountsView,
    ServiceAccountTokensView,
    ServiceAccountTokenView,
    ServiceAccountView,
)

ONE = "service-accounts/<uuid:account_id>/"

pz_urlpatterns = [
    pz_path("service-accounts/", ServiceAccountsView.as_view(), "service-accounts"),
    pz_path("service-accounts/names/", ServiceAccountNamesView.as_view(), "service-account-names"),
    pz_path(ONE, ServiceAccountView.as_view(), "service-account"),
    pz_path(ONE + "pause/", PauseServiceAccountView.as_view(), "pause-service-account"),
    pz_path(ONE + "resume/", ResumeServiceAccountView.as_view(), "resume-service-account"),
    pz_path(ONE + "picture/", ServiceAccountPictureView.as_view(), "service-account-picture"),
    pz_path(ONE + "tokens/", ServiceAccountTokensView.as_view(), "service-account-tokens"),
    pz_path(ONE + "tokens/<uuid:token_id>/", ServiceAccountTokenView.as_view(), "service-account-token"),
    pz_path(
        ONE + "tokens/<uuid:token_id>/rotate/", RotateServiceAccountTokenView.as_view(), "rotate-service-account-token"
    ),
]
