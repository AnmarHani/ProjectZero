# SPDX-License-Identifier: AGPL-3.0-only

from django.core.exceptions import ImproperlyConfigured
from django.http import Http404
from rest_framework import exceptions
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from orgdesk.core.errors import OdError, error_response, not_found_response
from orgdesk.core.permissions import CATALOGUE
from plane.authentication.session import BaseSessionAuthentication

ACCESS_RULES = {"open", "signed_in", "self", "custom"}


class OdAPIView(APIView):
    """Base of every view of ours. `access_rule` says who may call it and is enforced by the route gate."""

    access_rule = None
    authentication_classes = [BaseSessionAuthentication]

    @classmethod
    def as_view(cls, **initkwargs):
        rule = initkwargs.get("access_rule", cls.access_rule)
        if rule not in ACCESS_RULES and rule not in CATALOGUE:
            raise ImproperlyConfigured(f"{cls.__name__}.access_rule is {rule!r}: not a permission or {ACCESS_RULES}")
        return super().as_view(**initkwargs)

    def get_permissions(self):
        return [AllowAny()] if self.access_rule == "open" else super().get_permissions()

    def handle_exception(self, exc):
        if isinstance(exc, OdError):
            return error_response(exc, self.request)
        if isinstance(exc, (Http404, exceptions.NotFound)):
            return not_found_response(self.request)
        return super().handle_exception(exc)
