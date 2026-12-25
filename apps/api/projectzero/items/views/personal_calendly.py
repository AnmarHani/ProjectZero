# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework.response import Response

from projectzero.core.errors import Refused
from projectzero.core.views import PzAPIView
from projectzero.items.calendly import personal
from projectzero.items.views.calendly import TokenRequest


class PersonalConnectionView(PzAPIView):
    access_rule = "self"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not request.user.is_active or request.user.is_bot:
            raise Refused()


class PersonalCalendlyView(PersonalConnectionView):
    def get(self, request):
        return Response(personal.status(request.user))

    def put(self, request):
        body = TokenRequest(data=request.data)
        body.is_valid(raise_exception=True)
        personal.connect(request.user, body.validated_data["token"])
        return Response(personal.status(request.user))

    def delete(self, request):
        personal.disconnect(request.user)
        return Response(personal.status(request.user))


class PersonalReadNowView(PersonalConnectionView):
    def post(self, request):
        personal.request_read(request.user)
        return Response(personal.status(request.user))
