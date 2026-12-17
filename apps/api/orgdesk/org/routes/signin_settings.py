# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path, plane_path
from orgdesk.org.views.signin_settings import SignInMethodsView, SignInMethodView, SignInTestView
from orgdesk.org.views.signin_test import GoogleCallbackView

od_urlpatterns = [
    od_path("settings/sign-in/", SignInMethodsView.as_view(), "signin-settings"),
    od_path("settings/sign-in/<str:provider>/", SignInMethodView.as_view(), "signin-method", returns_data=False),
    od_path("settings/sign-in/<str:provider>/test/", SignInTestView.as_view(), "signin-test", returns_data=False),
]
plane_urlpatterns = [
    plane_path("auth/google/callback/", GoogleCallbackView.as_view(), "google-callback", returns_data=False),
]
