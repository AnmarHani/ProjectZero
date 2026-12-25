# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.views import PzAPIView
from projectzero.items import item_values

MOST_ITEMS = 200


class Items(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField())


class ReadValuesView(PzAPIView):
    """The values of the rows on a screen. An item that the caller may not open is as absent as one that never was."""

    access_rule = "custom"

    def post(self, request):
        body = Items(data=request.data)
        body.is_valid(raise_exception=True)
        ids = body.validated_data["ids"]
        if len(ids) > MOST_ITEMS:
            raise Invalid("too_many_ids", {"limit": MOST_ITEMS}, message_key="item_values.too_many_ids")
        found = item_values.read_for(request.user.id, set(ids), error_locale=i18n.current_locale())
        return Response({"values": {str(id): each for id, each in found.items()}})


class ItemValuesView(PzAPIView):
    access_rule = "custom"

    def put(self, request, issue_id):
        """A field that is left out keeps its value."""
        if not isinstance(request.data, dict):
            raise Invalid()
        with_ai = getattr(request, "pz_ai_assisted", False)
        return Response({"values": item_values.write(request.user, issue_id, request.data, ai_assisted=with_ai)})
