# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.tokens import (
    MyTokensView,
    MyTokenView,
    RotateTokenView,
    TokenAreasView,
    TokenSettingsView,
    TokensView,
    TokenView,
)

pz_urlpatterns = [
    pz_path("me/tokens/", MyTokensView.as_view(), "my-tokens"),
    pz_path("me/tokens/areas/", TokenAreasView.as_view(), "token-areas"),
    pz_path("me/tokens/<uuid:token_id>/", MyTokenView.as_view(), "my-token"),
    pz_path("me/tokens/<uuid:token_id>/rotate/", RotateTokenView.as_view(), "rotate-token"),
    pz_path("tokens/", TokensView.as_view(), "tokens"),
    pz_path("tokens/<uuid:token_id>/", TokenView.as_view(), "token"),
    pz_path("settings/tokens/", TokenSettingsView.as_view(), "token-settings"),
]
