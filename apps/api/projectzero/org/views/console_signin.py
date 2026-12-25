# SPDX-License-Identifier: AGPL-3.0-only

from urllib.parse import urlencode, urljoin

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.views import View

from projectzero.core import audit
from projectzero.org import password_tries, totp
from plane.authentication.adapter.error import AUTHENTICATION_ERROR_CODES, AuthenticationException
from plane.authentication.rate_limit import throttle_auth_redirect
from plane.authentication.utils.host import base_host
from plane.authentication.utils.login import user_login
from plane.license.models import InstanceAdmin
from plane.utils.ip_address import get_client_ip

# Beside Plane's. The sign-in form of the console knows them by number.
CODES = {**AUTHENTICATION_ERROR_CODES, totp.CODE_REQUIRED: 5811, totp.CODE_INVALID: 5812, totp.ACCOUNT_LOCKED: 5813}

SUCCEEDED, FAILED = "emergency_signin.succeeded", "emergency_signin.failed"
RECOVERY_CODE_USED = "emergency_signin.recovery_code_used"
audit.register_action(SUCCEEDED, "person")
audit.register_action(FAILED, "person", keys=("wrong",))
audit.register_action(RECOVERY_CODE_USED, "person")


class ConsoleSignInView(View):
    """In place of Plane's, which asks for no code and says which addresses have an account.

    Only who knows the password learns anything about the code.
    """

    access_rule = "open"

    @throttle_auth_redirect(is_admin=True)
    def post(self, request):
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        if not email or not password:
            return self._refuse("REQUIRED_ADMIN_EMAIL_PASSWORD", email)
        try:
            validate_email(email)
        except ValidationError:
            return self._refuse("INVALID_ADMIN_EMAIL", email)

        try:
            user = self._account(email, password)
        except AuthenticationException as too_many:
            return self._refuse(too_many.error_message, email)
        if user is None:
            return self._refuse("ADMIN_AUTHENTICATION_FAILED", email)
        outcome = totp.check(user, request.POST.get("code", ""))
        if outcome in (totp.CODE_REQUIRED, totp.CODE_INVALID):
            self._record(FAILED, user, wrong="code")
        if outcome in (totp.CODE_REQUIRED, totp.CODE_INVALID, totp.ACCOUNT_LOCKED):
            return self._refuse(outcome, email)
        if outcome == totp.RECOVERY_CODE:
            self._record(RECOVERY_CODE_USED, user, actor=user)
        self._record(SUCCEEDED, user, actor=user)
        return self._let_in(user)

    def _account(self, email, password):
        """The account of the console with this password, or None."""
        admins = InstanceAdmin.objects.filter(user__email=email, user__is_active=True).select_related("user")
        admin = admins.first()
        user = admin and admin.user
        if password_tries.is_right(self.request, user, email, password):
            return user
        if user:
            self._record(FAILED, user, wrong="password")
        return None

    def _let_in(self, user):
        # As Plane does.
        user.last_active = user.last_login_time = user.token_updated_at = timezone.now()
        user.last_login_ip = get_client_ip(request=self.request)
        user.last_login_uagent = self.request.headers.get("User-Agent", "")
        user.save()
        user_login(request=self.request, user=user, is_admin=True)
        totp.open_session(self.request)
        return HttpResponseRedirect(urljoin(base_host(request=self.request, is_admin=True), "general/"))

    def _record(self, action, user, actor=None, **after):
        with transaction.atomic():
            audit.record(action, actor=actor, target_id=user.id, after=after or None)

    def _refuse(self, name, email):
        told = AuthenticationException(CODES[name], name, {"email": email}).get_error_dict()
        return HttpResponseRedirect(urljoin(base_host(request=self.request, is_admin=True), f"?{urlencode(told)}"))
