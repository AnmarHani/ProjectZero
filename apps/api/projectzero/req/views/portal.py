# SPDX-License-Identifier: AGPL-3.0-only

from uuid import UUID

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.core.views import PzAPIView
from projectzero.org import people
from projectzero.req import portal, types


class Search(serializers.Serializer):
    q = serializers.CharField(max_length=255, allow_blank=True, default="")


class PortalTypesView(PzAPIView):
    """The request types that the caller may send."""

    access_rule = "signed_in"

    def get(self, request):
        search = Search(data=request.query_params)
        search.is_valid(raise_exception=True)
        return Response({"results": portal.types_for(request.user.id, search.validated_data["q"])})


class PortalDepartmentsView(PzAPIView):
    """For a question or a field whose answer is a department."""

    access_rule = "signed_in"

    def get(self, request):
        found = portal.known_departments(request.user.id).labelled(i18n.current_locale())
        return Response({"results": [{"id": each.id, "label": each.label} for each in found]})


class PortalTypeView(PzAPIView):
    """One of them. A draft, a retired type and one for other people are as unknown as one that never was."""

    access_rule = "signed_in"

    def get(self, request, type_id):
        """`?for=` a person: as it is for them. Who may not send it for others gets the same as for an unknown type."""
        user_id, whom = request.user.id, request.query_params.get("for")
        found = get_object_or_404(portal.offered_to(user_id), id=type_id)
        if whom and whom != str(user_id):
            get_object_or_404(types.submittable_by(user_id, for_others=True), id=type_id)
            whom = _person(whom).id
        return Response(portal.describe(found, user_id, whom))


def _person(id):
    try:
        return get_object_or_404(people.active(), id=UUID(id))
    except ValueError:
        raise NotFound() from None
