# SPDX-License-Identifier: AGPL-3.0-only

from django.core.exceptions import ImproperlyConfigured
from django.http import Http404
from rest_framework import exceptions
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.views import APIView

from projectzero.core import hooks
from projectzero.core.errors import Invalid, PzError, Refused, error_response, not_found_response
from projectzero.core.permissions import CATALOGUE, KINDS, ORGANIZATION
from plane.authentication.session import BaseSessionAuthentication

ACCESS_RULES = {"open", "signed_in", "self", "custom"}


class PzAPIView(APIView):
    """Base of every view of ours. `access_rule` says who may call it: one of ACCESS_RULES or a permission.

    `write_rule` takes its place for changes, for what many may read and few may change. A permission that does not act
    on the organization is checked in the place the address names, as `department_id`, `folder_id`, `project_id` or
    `type_id`, of a kind where it acts. An address that names none such is refused. With "self" and "custom" the view
    checks for itself.
    """

    access_rule = None
    write_rule = None
    authentication_classes = [BaseSessionAuthentication]

    @classmethod
    def as_view(cls, **initkwargs):
        rule = initkwargs.get("access_rule", cls.access_rule)
        for value in (rule, initkwargs.get("write_rule", cls.write_rule) or rule):
            if value not in ACCESS_RULES and value not in CATALOGUE:
                raise ImproperlyConfigured(f"{cls.__name__}: {value!r} is not a permission or one of {ACCESS_RULES}")
        return super().as_view(**initkwargs)

    def get_permissions(self):
        return [AllowAny()] if self.access_rule == "open" else super().get_permissions()

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        rule = self.access_rule if request.method in SAFE_METHODS else self.write_rule or self.access_rule
        if rule in CATALOGUE:
            place = _named_place(CATALOGUE[rule].acts_on, kwargs)
            if not place or not hooks.call("can", request.user.id, rule, place, default=False):
                raise Refused()

    def handle_exception(self, exc):
        if isinstance(exc, PzError):
            return error_response(exc, self.request)
        if isinstance(exc, (Http404, exceptions.NotFound)):
            return not_found_response(self.request)
        if isinstance(exc, exceptions.ValidationError):
            # Codes, because the texts of the framework are in English only.
            return error_response(Invalid(details={"fields": exc.get_codes()}), self.request)
        return super().handle_exception(exc)


def page_size(request, usual):
    """How many rows one page has. `per_page` asks for fewer or more of them, up to 100."""
    text = request.query_params.get("per_page") or ""
    return min(max(int(text), 1), 100) if text.isdecimal() else usual


def _named_place(acts_on, kwargs):
    if ORGANIZATION in acts_on:
        return {ORGANIZATION: True}
    for kind in KINDS:
        if kind in acts_on and f"{kind}_id" in kwargs:
            return {kind: kwargs[f"{kind}_id"]}
    return None
