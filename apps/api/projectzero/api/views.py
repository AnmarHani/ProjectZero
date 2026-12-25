# SPDX-License-Identifier: AGPL-3.0-only

from django.http import HttpResponse
from django.utils.http import content_disposition_header
from rest_framework import serializers

from projectzero.api.reference import files
from projectzero.core.i18n import LOCALES, current_locale
from projectzero.core.views import PzAPIView


class Asked(serializers.Serializer):
    as_ = serializers.ChoiceField(list(files.KINDS), default="openapi")
    lang = serializers.ChoiceField(LOCALES, required=False)
    download = serializers.BooleanField(default=False)

    def get_fields(self):
        """`as` cannot be the name of an attribute."""
        fields = super().get_fields()
        return {"as": fields.pop("as_"), **fields}


class ReferenceView(PzAPIView):
    """The reference of the addresses for programs, as a file for tools or as a text for an AI agent. It is the same for
    everybody and tells nothing about the organization."""

    access_rule = "signed_in"

    def get(self, request):
        query = Asked(data=request.query_params)
        query.is_valid(raise_exception=True)
        kind = files.KINDS[query.validated_data["as"]]
        path = kind.path(query.validated_data.get("lang") or current_locale())
        response = HttpResponse(path.read_bytes(), content_type=kind.content_type)
        response["Content-Disposition"] = content_disposition_header(query.validated_data["download"], kind.name)
        return response
