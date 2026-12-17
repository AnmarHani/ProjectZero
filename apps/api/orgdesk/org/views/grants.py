# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.errors import NotFound, Refused
from orgdesk.core.i18n import current_locale, t
from orgdesk.core.views import OdAPIView
from orgdesk.org import audience, changes, grants, people
from orgdesk.org.access import places
from orgdesk.org.audience import Kind
from orgdesk.org.models import Department, Grant, Group, Role
from orgdesk.org.views.roles import RoleName
from plane.utils.paginator import BasePaginator


class Place(serializers.Field):
    def to_internal_value(self, value):
        return places.parse(value)

    def to_representation(self, place):
        return place


class Where(serializers.Serializer):
    place = Place()


class Entry(serializers.Serializer):
    """One line of an audience, as `audience.make` takes it. Shown with a `label`."""

    kind = serializers.ChoiceField(Kind.choices)
    id = serializers.UUIDField(required=False)

    def validate(self, entry):
        if entry["kind"] == Kind.EVERYONE:
            return entry
        rows = {Kind.PERSON: people.active(), Kind.GROUP: Group.objects, Kind.DEPARTMENT: Department.objects}
        if "id" not in entry or not rows[entry["kind"]].filter(id=entry["id"]).exists():
            raise serializers.ValidationError("Nobody has this ID", code="does_not_exist")
        return entry

    def to_representation(self, entry):
        if entry.kind == Kind.EVERYONE:
            return {"kind": entry.kind, "label": t("access.everyone")}
        found = entry.user or entry.group or entry.department
        label = found.display_name if entry.user else found.label
        return {"kind": entry.kind, "id": found.id, "label": label}


class Reason(serializers.Serializer):
    reason = serializers.CharField(allow_blank=True, required=False)


class NewGrant(Reason):
    role = serializers.PrimaryKeyRelatedField(queryset=Role.objects.all())
    audience = Entry(many=True, allow_empty=False)


class GrantedBy(serializers.Serializer):
    id = serializers.UUIDField()
    display_name = serializers.CharField()


class GrantRow(serializers.Serializer):
    id = serializers.UUIDField()
    role = RoleName()
    audience = Entry(source="audience.entries", many=True)
    place = Place()
    by = GrantedBy(source="created_by")
    since = serializers.DateTimeField(source="created_at")


def _rows():
    """The grants that count, with the names to show. The same few queries for any number of them."""
    locale = current_locale()
    return (
        Grant.objects.filter(revoked_at=None)
        .select_related("created_by")
        .prefetch_related(
            Prefetch("role", Role.objects.labelled(locale)),
            "audience__entries__user",
            Prefetch("audience__entries__group", Group.objects.labelled(locale)),
            Prefetch("audience__entries__department", Department.objects.labelled(locale)),
        )
        .order_by("created_at", "id")
    )


class GrantsView(BasePaginator, OdAPIView):
    """Who has which role in one place, for those who decide that."""

    access_rule = "custom"

    def get(self, request):
        place = self._place(request.query_params)
        rows = _rows().filter(**Grant.columns(place))
        return self.paginate(request, queryset=rows, on_results=lambda rows: GrantRow(rows, many=True).data)

    def post(self, request):
        place = self._place(request.data)
        body = NewGrant(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with changes.change(request.user, wanted.get("reason")) as ch:
            grant = grants.grant(ch, wanted["role"], audience.make(wanted["audience"]), place)
        return Response(GrantRow(_rows().get(id=grant.id)).data, status=201)

    def _place(self, values):
        """Refused before anything else is looked at, so the answer does not tell what exists."""
        where = Where(data=values)
        where.is_valid(raise_exception=True)
        place = where.validated_data["place"]
        if not grants.may_decide(self.request.user.id, place):
            raise Refused()
        if not places.exists(place):
            raise NotFound()
        return place


class GrantView(OdAPIView):
    access_rule = "custom"

    def delete(self, request, grant_id):
        body = Reason(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user, body.validated_data.get("reason")) as ch:
            grant = get_object_or_404(Grant, id=grant_id, revoked_at=None)
            if not grants.may_decide(request.user.id, grant.place):
                raise NotFound()
            grants.revoke(ch, grant)
        return Response(status=204)
