# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.http import Http404
from django.shortcuts import render
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.auto.flow import connections, oauth
from projectzero.auto.flow_views import _body
from projectzero.auto.views import _Management
from projectzero.core import i18n
from projectzero.core.permissions import ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView


def _shown(request, row, status=200):
    return Response(connections.show(row, i18n.locale_of(request.user)), status=status)


class ConnectionsView(_Management):
    def get(self, request):
        locale = i18n.locale_of(request.user)
        rows = connections.of(request.user.id).order_by("name", "id")
        return Response(
            {
                "results": [connections.show(row, locale) for row in rows],
                "kinds": connections.kinds(locale),
                "places": connections.spots(request.user.id, locale),
            }
        )

    def post(self, request):
        return _shown(request, connections.create(request.user, _body(request)), 201)


class ConnectionView(_Management):
    def patch(self, request, connection_id):
        return _shown(request, connections.change(request.user, connection_id, _body(request)))

    def delete(self, request, connection_id):
        connections.delete(request.user, connection_id, force=request.query_params.get("force") == "true")
        return Response(status=204)


class CheckView(_Management):
    def post(self, request, connection_id):
        return _shown(request, connections.test(request.user, connection_id))


class SignInView(_Management):
    def post(self, request, connection_id):
        return Response({"url": connections.sign_in(request.user, connection_id)})


@method_decorator(never_cache, name="dispatch")
class CallbackView(PzAPIView):
    """Where Google and Microsoft send people back to. The page only tells how it went."""

    access_rule = "signed_in"

    def get(self, request, kind):
        if kind not in oauth.PROVIDERS:
            raise Http404
        state, code = request.GET.get("state", ""), request.GET.get("code", "")
        problem, locale = connections.signed_in(request.user, kind, state, code), i18n.locale_of(request.user)
        context = {
            "locale": locale,
            "dir": "rtl" if locale == "ar" else "ltr",
            "title": "flows.sign_in_failed" if problem else "flows.sign_in_done",
            "text": f"flows.problem.{problem}" if problem else "flows.sign_in_done_text",
        }
        return render(request, "signin_test.html", context)


class _MicrosoftApp(serializers.Serializer):
    client_id = serializers.RegexField(r"^[\w-]*$", max_length=100, required=False, allow_blank=True)
    tenant = serializers.RegexField(r"^[\w.-]*$", max_length=100, required=False, allow_blank=True)
    client_secret = serializers.CharField(max_length=500, required=False, allow_blank=True)


class _Apps(serializers.Serializer):
    microsoft = _MicrosoftApp()


class AppsView(PzAPIView):
    """The apps of the organization at Google and Microsoft. The one at Google is changed with the ways to sign in."""

    access_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response(oauth.apps())

    def put(self, request):
        """What is left out stays as it is. Another client ID or tenant deletes the stored secret."""
        body = _Apps(data=request.data)
        body.is_valid(raise_exception=True)
        oauth.save_app(request.user, body.validated_data["microsoft"])
        return Response(oauth.apps())
