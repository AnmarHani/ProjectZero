# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import NotFound
from projectzero.core.i18n import locale_of
from projectzero.core.permissions import ORG_SIGNIN_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import signin_settings
from projectzero.org.signin_settings import GOOGLE, PASSWORD
from projectzero.org.views import signin_test


class DomainField(serializers.RegexField):
    def __init__(self):
        super().__init__(r"^([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z0-9-]{2,63}\Z", max_length=253)

    def to_internal_value(self, data):
        return super().to_internal_value(data).lower()


class PasswordRequest(serializers.Serializer):
    enabled = serializers.BooleanField()


class GoogleRequest(PasswordRequest):
    client_id = serializers.CharField(max_length=255, allow_blank=True)
    # Empty keeps the stored one.
    client_secret = serializers.CharField(max_length=500, allow_blank=True)
    allowed_domains = serializers.ListField(child=DomainField(), max_length=50)

    def validate_allowed_domains(self, domains):
        return sorted(set(domains))


REQUESTS = {GOOGLE: GoogleRequest, PASSWORD: PasswordRequest}


class SignInMethodsView(PzAPIView):
    access_rule = ORG_SIGNIN_MANAGE

    def get(self, request):
        return Response({"results": [self.shown(name) for name in REQUESTS]})

    def shown(self, name):
        answer = signin_settings.shown(signin_settings.get(name), locale_of(self.request.user))
        if name == GOOGLE:
            answer["callback_address"] = signin_test.callback_address(self.request)
        return answer


class SignInMethodView(SignInMethodsView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if kwargs["provider"] not in REQUESTS:
            raise NotFound()

    def get(self, request, provider):
        return Response(self.shown(provider))

    def put(self, request, provider):
        body = REQUESTS[provider](data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        signin_settings.save(request.user, provider, body.validated_data)
        return self.get(request, provider)


class SignInTestView(SignInMethodView):
    """Answers with the address to open for the test, or at once with its result."""

    http_method_names = ["post"]

    def post(self, request, provider):
        address = None
        if provider == GOOGLE:
            address = signin_test.start(request)
        else:
            # Nothing can be set wrong here. But somebody who can repair sign-in must be able to come in this way.
            has_one = bool(request.user.password) and not request.user.is_password_autoset
            tested = signin_settings.fingerprint(signin_settings.get(provider))
            signin_settings.store_test(provider, tested, None if has_one else "no_password")
        return Response({"address": address, "last_test": None if address else self.shown(provider)["last_test"]})
