# SPDX-License-Identifier: AGPL-3.0-only

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import email_rules, hooks, i18n, notify
from projectzero.core.errors import Invalid
from projectzero.core.notify_models import NotifyPref
from projectzero.core.views import PzAPIView
from plane.app.permissions import ROLE, allow_permission
from plane.app.serializers import NotificationSerializer
from plane.app.views import MarkAllReadNotificationViewSet, NotificationViewSet, UnreadNotificationEndpoint
from plane.db.models import Notification, UserNotificationPreference


# The choice "Requests and approvals" in Plane's filter of the inbox, beside its own three.
REQUESTS = "requests"


def _about_requests(notices):
    return notices.filter(data__pz__kind__in=[name for name, kind in notify.KINDS.items() if kind.label_key])


def hide_in_notices(request, response):
    """A notice keeps what it told, but not the name of a file or the number of an item that the person may not see."""
    told = response.data
    if response.status_code != 200 or not told:
        return
    rows = told if isinstance(told, list) else told.get("results", [told])
    hooks.call("blank_hidden_file_notices", rows, request.user)
    hooks.call("hide_in_told", [row.get("data") for row in rows], request.user)


hooks.register("hide_in_notices", hide_in_notices)


class NotificationListView(NotificationViewSet):
    """Plane's list with our notices in it. Plane leaves them out, although it counts them as unread."""

    access_rule = "self"

    def list(self, request, slug):
        notify.settle(request.user.id)
        response = super().list(request, slug=slug)
        if isinstance(response.data, list):  # asked for without pages, which Plane's own page never does
            planes = [] if self._types() == {REQUESTS} else response.data
            rows = [*planes, *NotificationSerializer(self._ours(), many=True).data]
            response.data = sorted(rows, key=lambda row: row["created_at"], reverse=True)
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


class UnreadCountView(UnreadNotificationEndpoint):
    """Plane's count, after what asked the person to act and is done now became read."""

    access_rule = "self"
    use_read_replica = False

    def get(self, request, slug):
        notify.settle(request.user.id)
        return super().get(request, slug=slug)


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
    in_app = serializers.BooleanField(required=False, allow_null=True)
    email = serializers.BooleanField(required=False)


class SwitchesSerializer(serializers.Serializer):
    results = SwitchSerializer(many=True)


class NotificationPreferencesView(PzAPIView):
    """What a person wants to hear about, and where. Kinds that never go by email here say so in `email_state`."""

    access_rule = "self"

    def get(self, request):
        user, locale = request.user, i18n.locale_of(request.user)
        states = email_rules.states()
        chosen = {pref.kind: pref for pref in NotifyPref.objects.filter(user=user)}
        planes = UserNotificationPreference.objects.filter(user=user).first() or UserNotificationPreference()
        results = []
        for group, kinds in email_rules.kinds().items():
            for name in kinds:
                if name not in states:
                    continue
                known, pref = notify.KINDS.get(name), chosen.get(name) or NotifyPref()
                field = email_rules.ITEM_FIELDS.get(name)
                wanted = getattr(planes, field) if field else pref.email
                results.append(
                    {
                        "kind": name,
                        "group": {"key": group, "label": i18n.t(f"email_kinds.group.{group}", locale)},
                        "label": email_rules.label(name, locale),
                        "needs_action": bool(known and known.needs_action),
                        # None: it always is in the inbox, or it never is.
                        "in_app": pref.in_app if known and not known.needs_action else None,
                        "email": email_rules.goes(states[name], wanted),
                        "email_state": states[name],
                    }
                )
        return Response({"results": results})

    @transaction.atomic
    def put(self, request):
        """Takes some of the kinds that `get` lists, with `in_app`, `email` or both."""
        body = SwitchesSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        states, planes = email_rules.states(), {}
        for switch in body.validated_data["results"]:
            kind, email, in_app = switch["kind"], switch.get("email"), switch.get("in_app")
            if kind not in states:
                raise Invalid("unknown_kind", {"kind": kind}, message_key="email_kinds.unknown")
            known = notify.KINDS.get(kind)
            if in_app is False and known and known.needs_action:
                raise Invalid("notice_needs_action", {"kind": kind}, message_key="notices.needs_action")
            if email is False and states[kind] == email_rules.State.REQUIRED:
                raise Invalid("email_required", {"kind": kind}, message_key="email_kinds.required")
            wanted = {}
            # What the organization has decided is not kept as the person's own choice.
            if email is not None and states[kind] == email_rules.State.OPTIONAL:
                wanted["email"] = email
            if field := email_rules.ITEM_FIELDS.get(kind):
                planes |= {field: value for value in wanted.values()}
                continue
            if in_app is not None and known and not known.needs_action:
                wanted["in_app"] = in_app
            if wanted:
                NotifyPref.objects.update_or_create(user=request.user, kind=kind, defaults=wanted)
        if planes:
            UserNotificationPreference.objects.filter(user=request.user).update(**planes)
        return self.get(request)
