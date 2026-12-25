# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import org_settings
from projectzero.core.i18n import LOCALES
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView
from plane.db.models import Workspace


class OrgSettingsSerializer(serializers.ModelSerializer):
    default_locale = serializers.ChoiceField(LOCALES, required=False)
    timezone = serializers.ChoiceField(Workspace.TIMEZONE_CHOICES, required=False)
    currency = serializers.RegexField(r"^[A-Z]{3}$", required=False)

    class Meta:
        model = OrgSettings
        fields = org_settings.KEYS


class OrgSettingsView(PzAPIView):
    access_rule = "signed_in"
    write_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response(OrgSettingsSerializer(OrgSettings.get()).data)

    def put(self, request):
        """What is left out stays as it is."""
        body = OrgSettingsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(OrgSettingsSerializer(org_settings.update(request.user, body.validated_data)).data)
