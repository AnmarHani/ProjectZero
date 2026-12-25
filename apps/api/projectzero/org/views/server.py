# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import machine
from projectzero.core.i18n import locale_of
from projectzero.core.jobs_views import backups
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org.server import facts, releases, updates


class CheckRequest(serializers.Serializer):
    automatic = serializers.BooleanField()


class UpdateRequest(serializers.Serializer):
    version = serializers.RegexField(rf"\A{releases.VERSION}\Z")


class ServerView(PzAPIView):
    """The version, how the server is set up, and how it does."""

    access_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response(
            {
                **releases.shown(OrgSettings.get(), locale_of(request.user)),
                "updater": updates.updater(),
                "update": updates.current(),
                "https": facts.https(),
                "backups": backups(),
                "memory": machine.memory(),
                "disk": machine.disk(),
                "services": facts.services(),
            }
        )


class ReleasesView(PzAPIView):
    """The part about versions alone. It asks no other service, so it answers at once."""

    access_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response(releases.shown(OrgSettings.get(), locale_of(request.user)))

    def put(self, request):
        body = CheckRequest(data=request.data)
        body.is_valid(raise_exception=True)
        releases.switch(request.user, body.validated_data["automatic"])
        return self.get(request)

    def post(self, request):
        """Check now."""
        releases.check()
        return self.get(request)


class UpdateView(PzAPIView):
    """Asked every few seconds while an update runs."""

    access_rule = ORG_SETTINGS_MANAGE

    def get(self, request):
        return Response({"version": releases.installed(), "updater": updates.updater(), "update": updates.current()})

    def post(self, request):
        body = UpdateRequest(data=request.data)
        body.is_valid(raise_exception=True)
        updates.start(request.user, body.validated_data["version"])
        return self.get(request)
