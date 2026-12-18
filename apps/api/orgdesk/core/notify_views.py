# SPDX-License-Identifier: AGPL-3.0-only

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import hooks, i18n, notify
from orgdesk.core.errors import Invalid
from orgdesk.core.notify_models import NotifyPref
from orgdesk.core.views import OdAPIView
from plane.app.permissions import ROLE, allow_permission
from plane.app.serializers import NotificationSerializer
from plane.app.views import MarkAllReadNotificationViewSet, NotificationViewSet
from plane.db.models import Notification


# The choice "Requests and approvals" in Plane's filter of the inbox, beside its own three.
REQUESTS = "requests"


def _about_requests(notices):
    return notices.filter(data__od__kind__in=[name for name, kind in notify.KINDS.items() if kind.label_key])


class NotificationListView(NotificationViewSet):
    """Plane's list with our notices in it. Plane leaves them out, although it counts them as unread."""

    access_rule = "self"

    def list(self, request, slug):
        response = super().list(request, slug=slug)
        if isinstance(response.data, list):  # asked for without pages, which Plane's own page never does
            planes = [] if self._types() == {REQUESTS} else response.data
            rows = [*planes, *NotificationSerializer(self._ours(), many=True).data]
            response.data = sorted(rows, key=lambda row: row["created_at"], reverse=True)
        if response.status_code == 200:
            # A notice of a file that became the file of a field the person may not see loses its name (FR-08.3).
            rows = response.data if isinstance(response.data, list) else response.data.get("results") or []
            hooks.call("blank_hidden_file_notices", rows, request.user)
        return response

    def paginate(self, request, queryset, **kwargs):
        if self._types() == {REQUESTS}:  # A type that Plane does not know, so it would show all of its own.
            queryset = queryset.filter(pk__in=[])
        return super().paginate(request, queryset=queryset | self._ours(), **kwargs)

    def _types(self):
        return set(self.request.GET.get("type", "all").split(","))

    def _ours(self):
        """Our notices that match what Plane's list was asked for."""
        asked, types = self.request.GET, self._types()
        ours = Notification.objects.filter(
            workspace__slug=self.kwargs["slug"], receiver=self.request.user, entity_name=notify.ENTITY
        )
        # None of ours is a mention, and Plane's types are about a person's part in a work item.
        if asked.get("mentioned") or REQUESTS not in types and {"assigned", "created", "subscribed"} & types:
            return ours.none()
        if REQUESTS in types:
            ours = _about_requests(ours)
        if asked.get("snoozed") == "true":
            ours = ours.filter(snoozed_till__isnull=False)
        else:
            ours = ours.filter(Q(snoozed_till=None) | Q(snoozed_till__gte=timezone.now()))
        ours = ours.filter(archived_at__isnull=asked.get("archived") != "true")
        if asked.get("read") in ("true", "false"):
            ours = ours.filter(read_at__isnull=asked["read"] == "false")
        return ours


class MarkAllReadView(MarkAllReadNotificationViewSet):
    """While the inbox shows only requests, only these are marked. Plane would mark all that the person has."""

    access_rule = "self"

    @allow_permission(allowed_roles=[ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def create(self, request, slug):
        asked = request.data
        if asked.get("type") != REQUESTS:
            return super().create(request, slug=slug)
        unread = Notification.objects.filter(workspace__slug=slug, receiver=request.user, read_at=None)
        shown = {"snoozed_till__isnull": not asked.get("snoozed"), "archived_at__isnull": not asked.get("archived")}
        _about_requests(unread.filter(entity_name=notify.ENTITY, **shown)).update(read_at=timezone.now())
        return Response({"message": "Successful"})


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
        for name, kind in notify.KINDS.items():
            pref = (not kind.needs_action and chosen.get(name)) or NotifyPref()
            results.append(
                {
                    "kind": name,
                    "label": kind.label_key and i18n.t(kind.label_key),
                    "needs_action": kind.needs_action,
                    "in_app": pref.in_app,
                    "email": pref.email,
                }
            )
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
