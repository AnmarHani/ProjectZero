# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.views import OdAPIView
from orgdesk.req import portal


class Search(serializers.Serializer):
    q = serializers.CharField(max_length=255, allow_blank=True, default="")


class PortalTypesView(OdAPIView):
    """The request types that the caller may send."""

    access_rule = "signed_in"

    def get(self, request):
        search = Search(data=request.query_params)
        search.is_valid(raise_exception=True)
        return Response({"results": portal.types_for(request.user.id, search.validated_data["q"])})


class PortalTypeView(OdAPIView):
    """One of them. A draft, a retired type and one for other people are as unknown as one that never was."""

    access_rule = "signed_in"

    def get(self, request, type_id):
        return Response(portal.describe(get_object_or_404(portal.open_to(request.user.id), id=type_id)))
