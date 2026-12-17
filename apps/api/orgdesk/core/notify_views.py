# SPDX-License-Identifier: AGPL-3.0-only

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import notify
from orgdesk.core.errors import Invalid
from orgdesk.core.notify_models import NotifyPref
from orgdesk.core.views import OdAPIView
from plane.app.serializers import NotificationSerializer
from plane.app.views import NotificationViewSet
from plane.db.models import Notification


class NotificationListView(NotificationViewSet):
    """Plane's list with our notices in it. Plane leaves them out, although it counts them as unread."""

    access_rule = "self"

    def list(self, request, slug):
        response = super().list(request, slug=slug)
        if isinstance(response.data, list):  # asked for without pages, which Plane's own page never does
            rows = [*response.data, *NotificationSerializer(self._ours(), many=True).data]
            response.data = sorted(rows, key=lambda row: row["created_at"], reverse=True)
        return response

    def paginate(self, request, queryset, **kwargs):
        return super().paginate(request, queryset=queryset | self._ours(), **kwargs)

    def _ours(self):
        """Our notices that match what Plane's list was asked for."""
        asked = self.request.GET
        ours = Notification.objects.filter(
            workspace__slug=self.kwargs["slug"], receiver=self.request.user, entity_name=notify.ENTITY
        )
        # None of ours is a mention, and these types are about a person's part in a work item of Plane's.
        if asked.get("mentioned") or {"assigned", "created", "subscribed"} & set(asked.get("type", "").split(",")):
            return ours.none()
        if asked.get("snoozed") == "true":
            ours = ours.filter(snoozed_till__isnull=False)
        else:
            ours = ours.filter(Q(snoozed_till=None) | Q(snoozed_till__gte=timezone.now()))
        ours = ours.filter(archived_at__isnull=asked.get("archived") != "true")
        if asked.get("read") in ("true", "false"):
            ours = ours.filter(read_at__isnull=asked["read"] == "false")
        return ours


class SwitchSerializer(serializers.Serializer):
    kind = serializers.CharField()
    in_app = serializers.BooleanField()
    email = serializers.BooleanField()

    def validate_kind(self, kind):
        if kind not in notify.KINDS:
            raise serializers.ValidationError(code="unknown_kind")
        return kind


class SwitchesSerializer(serializers.Serializer):
    results = SwitchSerializer(many=True)


class NotificationPreferencesView(OdAPIView):
    access_rule = "self"

    def get(self, request):
        chosen = {pref.kind: pref for pref in NotifyPref.objects.filter(user=request.user)}
        results = []
        for kind, (needs_action, *_) in sorted(notify.KINDS.items()):
            pref = (not needs_action and chosen.get(kind)) or NotifyPref()
            results.append({"kind": kind, "needs_action": needs_action, "in_app": pref.in_app, "email": pref.email})
        return Response({"results": results})

    def put(self, request):
        """Takes what `get` returns. Kinds that are left out stay as they are."""
        body = SwitchesSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            for switch in body.validated_data["results"]:
                kind, places = switch["kind"], {"in_app": switch["in_app"], "email": switch["email"]}
                if not notify.KINDS[kind].needs_action:
                    NotifyPref.objects.update_or_create(user=request.user, kind=kind, defaults=places)
                elif not all(places.values()):
                    raise Invalid("notice_needs_action", {"kind": kind}, message_key="notices.needs_action")
        return self.get(request)
