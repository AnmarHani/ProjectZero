# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path, plane_path
from projectzero.org.views.signin_settings import SignInMethodsView, SignInMethodView, SignInTestView
from projectzero.org.views.signin_test import GoogleCallbackView

pz_urlpatterns = [
    pz_path("settings/sign-in/", SignInMethodsView.as_view(), "signin-settings"),
    pz_path("settings/sign-in/<str:provider>/", SignInMethodView.as_view(), "signin-method", returns_data=False),
    pz_path("settings/sign-in/<str:provider>/test/", SignInTestView.as_view(), "signin-test", returns_data=False),
]
plane_urlpatterns = [
    plane_path("auth/google/callback/", GoogleCallbackView.as_view(), "google-callback", returns_data=False),
]
