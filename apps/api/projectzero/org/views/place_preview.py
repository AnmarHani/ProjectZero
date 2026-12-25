# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.org import places
from projectzero.org.views.places import Move


class PlacePreviewView(PzAPIView):
    access_rule = "custom"

    def get(self, request):
        params = {
            key: request.query_params.get(key) or None for key in ("kind", "id", "department", "folder", "before")
        }
        body = Move(data=params)
        body.is_valid(raise_exception=True)
        return Response(places.preview(request.user.id, **body.validated_data))
