# SPDX-License-Identifier: AGPL-3.0-only

"""A test of Google sign-in. It goes the way of a real one, to Google and back, and stops before anybody is signed in:
it starts no session, creates no account and links none.

Google sends both to the same address. The `state` tells them apart: the one of a test is signed, works once, and only
in the browser of the person who started it.
"""

from urllib.parse import urlencode

import requests
from django.core import signing
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from projectzero.core.errors import Conflict
from projectzero.core.i18n import locale_of
from projectzero.core.permissions import ORG_SIGNIN_MANAGE, ORGANIZATION
from projectzero.org import access, identity, signin_settings
from projectzero.org.signin_settings import GOOGLE
from plane.authentication.adapter.error import AuthenticationException
from plane.authentication.adapter.oauth import OauthAdapter
from plane.authentication.provider.oauth.google import GoogleOAuthProvider
from plane.authentication.utils.oauth_state import validate_oauth_state
from plane.authentication.views.app.google import GoogleCallbackEndpoint

MARK = "test."
SALT = "projectzero.signin.test"
SECONDS_TO_FINISH = 600
SECONDS_TO_ANSWER = 10


class Failed(Exception):
    """`signin.<problem>` explains it."""

    def __init__(self, problem):
        super().__init__(problem)
        self.problem = problem


class GoogleTest(GoogleOAuthProvider):
    """Plane's provider, but also while the method is off, and with a reason for each failure."""

    def __init__(self, request, code=None, state=None):
        client_id, client_secret = signin_settings.google_client()
        address = callback_address(request)
        asked = {
            "client_id": client_id,
            "scope": self.scope,
            "redirect_uri": address,
            "response_type": "code",
            "prompt": "select_account",
            "state": state,
        }
        OauthAdapter.__init__(
            self,
            request,
            self.provider,
            client_id,
            self.scope,
            address,
            f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(asked)}",
            self.token_url,
            self.userinfo_url,
            client_secret,
            code,
        )

    def get_user_token(self, data, headers=None):
        is_ok, told = _ask("POST", self.token_url, data=data)
        if is_ok:
            return told
        if told.get("error") == "invalid_client":
            is_unknown = "not found" in str(told.get("error_description")).lower()
            raise Failed("client_not_found" if is_unknown else "secret_refused")
        raise Failed("callback_refused" if told.get("error") == "redirect_uri_mismatch" else "not_finished")

    def get_user_response(self):
        headers = {"Authorization": f"Bearer {self.token_data['access_token']}"}
        is_ok, told = _ask("GET", self.userinfo_url, headers=headers)
        if not is_ok:
            raise Failed("not_finished")
        return told


def _ask(method, url, **what):
    try:
        answer = requests.request(method, url, timeout=SECONDS_TO_ANSWER, **what)
        told = answer.json()
    except requests.RequestException:
        raise Failed("not_reachable") from None
    return answer.ok, told if isinstance(told, dict) else {}


def callback_address(request):
    """Where Google sends people back to. As Plane makes it."""
    return f"{'https' if request.is_secure() else 'http'}://{request.get_host()}/auth/google/callback/"


def start(request):
    """The address at Google to open, or None when the test has already failed."""
    row = signin_settings.get(GOOGLE)
    if not (row.allowed_domains and all(signin_settings.google_client())):
        raise Conflict("incomplete", message_key="signin.incomplete")
    tested = signin_settings.fingerprint(row)
    try:
        # With a wrong client or callback address, Google shows a page of its own and nobody comes back. So ask with
        # a code that cannot be right: Google looks at the client first and at the code last.
        GoogleTest(request, code="test").set_token_data()
    except Failed as failed:
        if failed.problem != "not_finished":
            signin_settings.store_test(GOOGLE, tested, failed.problem)
            return None
    state = MARK + signing.dumps(str(request.user.id), salt=SALT)
    request.session["state"] = state
    return GoogleTest(request, state=state).get_auth_url()


class GoogleCallbackView(GoogleCallbackEndpoint):
    """Plane's, except for a test."""

    access_rule = "open"

    def get(self, request):
        state = request.GET.get("state") or ""
        # Whatever is wrong with a test, it never becomes a sign-in.
        return _result(request, state) if state.startswith(MARK) else super().get(request)


@never_cache
def _result(request, state):
    if _is_running(request, state):
        row = signin_settings.get(GOOGLE)
        tested, problem = signin_settings.fingerprint(row), _problem(request, row.allowed_domains)
        signin_settings.store_test(GOOGLE, tested, problem)
    else:
        problem = "test_over"
    locale = locale_of(request.user)
    context = {
        "locale": locale,
        "dir": "rtl" if locale == "ar" else "ltr",
        "title": "signin.test_failed" if problem else "signin.test_passed",
        "text": f"signin.{problem or 'test_passed_text'}",
    }
    return render(request, "signin_test.html", context)


def _is_running(request, state):
    try:
        started_by = signing.loads(state.removeprefix(MARK), salt=SALT, max_age=SECONDS_TO_FINISH)
    except signing.BadSignature:
        return False
    return (
        validate_oauth_state(request, state)
        and str(request.user.id) == started_by
        and access.can(request.user.id, ORG_SIGNIN_MANAGE, {ORGANIZATION: True})
    )


def _problem(request, domains):
    """Why this account could not come in, or None."""
    code = request.GET.get("code")
    if not code:
        return "not_finished"
    google = GoogleTest(request, code=code)
    try:
        google.set_token_data()
        google.set_user_data()
    except Failed as failed:
        return failed.problem
    except AuthenticationException:
        return "email_not_verified"
    told = google.user_data
    return None if identity.is_allowed(GOOGLE, told["email"] or "", told["hd"], domains) else "domain_not_allowed"
