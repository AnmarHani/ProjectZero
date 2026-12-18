# SPDX-License-Identifier: AGPL-3.0-only

from contextlib import nullcontext

from django.db import transaction
from django.db.models import Count, Prefetch
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.settings import api_settings

from orgdesk.core import i18n
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.core.views import OdAPIView
from orgdesk.ins import dashboards, spec, starters
from orgdesk.ins.dashboard_models import Card, Dashboard
from orgdesk.org import changes
from orgdesk.org.models import Department, Team
from orgdesk.org.views.grants import Entry


class Names(serializers.Serializer):
    """One of them is enough."""

    en = serializers.CharField(max_length=255, allow_blank=True, default="")
    ar = serializers.CharField(max_length=255, allow_blank=True, default="")

    def validate(self, names):
        if not (names["en"] or names["ar"]):
            raise serializers.ValidationError("No name", code="no_name")
        return names


class Tree(serializers.JSONField):
    def to_internal_value(self, data):
        if problem := spec.tree_problem(data):
            raise serializers.ValidationError(problem, code=problem)
        return data


class Layout(serializers.Serializer):
    """A place in a grid of 12 columns. Widgets may overlap here; the grid on the page keeps them apart."""

    x = serializers.IntegerField(min_value=0, max_value=11)
    y = serializers.IntegerField(min_value=0)
    w = serializers.IntegerField(min_value=1, max_value=12)
    h = serializers.IntegerField(min_value=1, max_value=12)

    def validate(self, place):
        # A change of a widget is partial, which lets a place without some of its keys through.
        if missing := [key for key in "xywh" if key not in place]:
            raise serializers.ValidationError({missing[0]: "Required"}, code="required")
        if place["x"] + place["w"] > 12:
            raise serializers.ValidationError("Past the last column", code="too_wide")
        return place


class Place(Layout):
    card = serializers.UUIDField()


class Sharing(serializers.Serializer):
    view = Entry(many=True)
    edit = Entry(many=True)


class NewDashboard(serializers.Serializer):
    name = Names()
    starter = serializers.ChoiceField(list(starters.STARTERS), allow_null=True, required=False)


class DashboardChange(serializers.Serializer):
    name = Names(required=False)
    filters = Tree(required=False)
    sharing = Sharing(required=False)
    layout = Place(many=True, required=False)
    version = serializers.IntegerField(required=False)
    owner = serializers.ChoiceField(["me"], required=False)


class CardBody(serializers.Serializer):
    kind = serializers.ChoiceField(spec.KINDS)
    title = serializers.CharField(max_length=255, allow_blank=True, default="")
    spec = serializers.JSONField()
    layout = Layout()


def _first_problem(codes, path=()):
    """(path, code) of the first problem in the codes of a serializer's errors."""
    if isinstance(codes, dict):
        key, inner = next((key, inner) for key, inner in codes.items() if inner)
        return _first_problem(inner, path if key == api_settings.NON_FIELD_ERRORS_KEY else (*path, str(key)))
    if isinstance(codes, list):
        index, inner = next((index, inner) for index, inner in enumerate(codes) if inner)
        return (path, inner) if isinstance(inner, str) else _first_problem(inner, (*path, str(index)))
    return path, codes


def _codes(body):
    return serializers.ValidationError(body.errors).get_codes()


def _invalid_dashboard(fields):
    return Invalid("invalid_dashboard", {"fields": fields}, message_key="dashboards.invalid_dashboard")


def _dashboard_body(serializer, data):
    body = serializer(data=data)
    if not body.is_valid():
        raise _invalid_dashboard({key: _first_problem(inner)[1] for key, inner in _codes(body).items()})
    return body.validated_data


def _card_body(data, card=None):
    """The checked values of a new card, or of those that change."""
    body = CardBody(data=data, partial=card is not None)
    if not body.is_valid():
        path, code = _first_problem(_codes(body))
        raise Invalid("invalid_card", {"path": ".".join(path), "code": code}, message_key="dashboards.invalid_card")
    values = dict(body.validated_data)
    if "kind" in values or "spec" in values:
        values["spec"] = spec.check(values.get("kind", card and card.kind), values.get("spec", card and card.spec))
    return values


def _with_names(rows):
    """The lines of both lists with what they are called, in the same few queries for any number of dashboards."""
    locale = i18n.current_locale()
    for column in ("view_audience", "edit_audience"):
        rows = rows.prefetch_related(
            f"{column}__entries__user",
            Prefetch(f"{column}__entries__team", Team.objects.labelled(locale)),
            Prefetch(f"{column}__entries__department", Department.objects.labelled(locale)),
        )
    return rows


def _card(card):
    return {
        "id": card.id,
        "kind": card.kind,
        "title": card.title,
        "spec": card.spec,
        "layout": card.layout,
        "version": card.version,
    }


def _row(dashboard, user_id, locale, cards=None):
    """Who it is shared with is told only to who may change it: a team's name does not travel through a dashboard."""
    editable = dashboards.can_edit(user_id, dashboard)
    lists = {"view": dashboard.view_audience, "edit": dashboard.edit_audience}
    row = {
        "id": dashboard.id,
        "name": i18n.name(dashboard.name_en, dashboard.name_ar, locale),
        "owner": dashboard.owner and {"id": dashboard.owner.id, "display_name": dashboard.owner.display_name},
        "sharing": {
            name: sorted(Entry(found.entries.all(), many=True).data, key=lambda entry: (entry["kind"], entry["label"]))
            if editable and found
            else []
            for name, found in lists.items()
        },
        "is_mine": dashboard.owner_id == user_id,
        "can_edit": editable,
        "is_shared": any(lists.values()),
        "owner_gone": dashboards.owner_gone(dashboard),
        "updated_at": dashboard.updated_at,
        "version": dashboard.version,
    }
    if cards is None:
        return row | {"card_count": dashboard.card_count}
    in_order = sorted(cards, key=lambda card: (card.layout["y"], card.layout["x"], card.created_at))
    return row | {"filters": dashboard.filters, "cards": [_card(card) for card in in_order]}


def _answer(request, dashboard_id, status=200):
    user_id = request.user.id
    dashboard = _with_names(dashboards.visible_to(user_id).select_related("owner").filter(id=dashboard_id)).first()
    if dashboard is None:
        raise NotFound()
    return Response(_row(dashboard, user_id, i18n.current_locale(), dashboard.cards.all()), status=status)


def _changed(dashboard):
    """A grid that saves a layout it read before this answers `changed_elsewhere`."""
    dashboard.version += 1
    dashboard.save(update_fields=["version", "updated_at"])


class DashboardsView(OdAPIView):
    access_rule = "signed_in"

    def get(self, request):
        user_id, locale = request.user.id, i18n.current_locale()
        found = _with_names(dashboards.visible_to(user_id).select_related("owner").annotate(card_count=Count("cards")))
        rows = [_row(dashboard, user_id, locale) for dashboard in found]
        return Response({"results": sorted(rows, key=lambda row: (not row["is_mine"], row["name"]["label"].lower()))})

    def post(self, request):
        values = _dashboard_body(NewDashboard, request.data)
        with transaction.atomic():
            names = values["name"]
            dashboard = Dashboard.objects.create(owner=request.user, name_en=names["en"], name_ar=names["ar"])
            if values.get("starter"):
                starters.add(dashboard, values["starter"], i18n.locale_of(request.user))
        return _answer(request, dashboard.id, status=201)


class DashboardView(OdAPIView):
    access_rule = "signed_in"

    def get(self, request, dashboard_id):
        return _answer(request, dashboard_id)

    def patch(self, request, dashboard_id):
        user, data = request.user, request.data
        # Audiences are written only inside a change.
        with changes.change(user) if "sharing" in data else nullcontext(), transaction.atomic():
            dashboard = dashboards.get_for(user.id, dashboard_id, lock=True)
            if "owner" in data:
                if dashboard.owner_id != user.id and not dashboards.may_take_over(user.id, dashboard):
                    raise Refused("owner_only", message_key="dashboards.owner_only")
                dashboard.owner = user
            if not dashboards.can_edit(user.id, dashboard):
                raise Refused("view_only", message_key="dashboards.view_only")
            if "sharing" in data and dashboard.owner_id != user.id:
                raise Refused("owner_only", message_key="dashboards.owner_only")
            values = _dashboard_body(DashboardChange, data)
            if "version" in values and values["version"] != dashboard.version:
                raise Conflict("changed_elsewhere", message_key="dashboards.changed_elsewhere")
            if "name" in values:
                dashboard.name_en, dashboard.name_ar = values["name"]["en"], values["name"]["ar"]
            if "filters" in values:
                dashboard.filters = values["filters"]
            if "sharing" in values:
                dashboards.share(dashboard, values["sharing"]["view"], values["sharing"]["edit"])
            if "layout" in values:
                _move(dashboard, values["layout"])
                dashboard.version += 1
            dashboard.save()
        return _answer(request, dashboard_id)

    def delete(self, request, dashboard_id):
        user_id = request.user.id
        with transaction.atomic():
            dashboard = dashboards.get_for(user_id, dashboard_id, lock=True)
            if dashboard.owner_id != user_id and not dashboards.may_take_over(user_id, dashboard):
                raise Refused("owner_only", message_key="dashboards.owner_only")
            dashboard.delete()
        return Response(status=204)


def _move(dashboard, places):
    """Many widgets in one call, all of this dashboard."""
    cards = {card.id: card for card in dashboard.cards.all()}
    if any(place["card"] not in cards for place in places):
        raise _invalid_dashboard({"layout": "unknown_card"})
    now = timezone.now()
    for place in places:
        card = cards[place["card"]]
        card.layout, card.updated_at = {key: place[key] for key in "xywh"}, now
    Card.objects.bulk_update([cards[place["card"]] for place in places], ["layout", "updated_at"])


def _editable(user_id, dashboard_id):
    dashboard = dashboards.get_for(user_id, dashboard_id, lock=True)
    if not dashboards.can_edit(user_id, dashboard):
        raise Refused("view_only", message_key="dashboards.view_only")
    return dashboard


class CardsView(OdAPIView):
    access_rule = "signed_in"

    def post(self, request, dashboard_id):
        with transaction.atomic():
            dashboard = _editable(request.user.id, dashboard_id)
            values = _card_body(request.data)
            if dashboard.cards.count() >= dashboards.MOST_CARDS:
                raise Conflict(
                    "too_many_cards", {"most": dashboards.MOST_CARDS}, message_key="dashboards.too_many_cards"
                )
            card = dashboard.cards.create(**values)
            _changed(dashboard)
        return Response(_card(card), status=201)


class CardView(OdAPIView):
    access_rule = "signed_in"

    def patch(self, request, dashboard_id, card_id):
        with transaction.atomic():
            dashboard, card = self._card(request, dashboard_id, card_id)
            values = _card_body(request.data, card)
            if (values.get("kind", card.kind), values.get("spec", card.spec)) != (card.kind, card.spec):
                card.version += 1
            for key, value in values.items():
                setattr(card, key, value)
            card.save()
            _changed(dashboard)
        return Response(_card(card))

    def delete(self, request, dashboard_id, card_id):
        with transaction.atomic():
            dashboard, card = self._card(request, dashboard_id, card_id)
            card.delete()
            _changed(dashboard)
        return Response(status=204)

    def _card(self, request, dashboard_id, card_id):
        """A card of another dashboard is not found here, also for who may change both."""
        dashboard = dashboards.get_for(request.user.id, dashboard_id, lock=True)
        card = dashboard.cards.filter(id=card_id).first()
        if card is None:
            raise NotFound()
        if not dashboards.can_edit(request.user.id, dashboard):
            raise Refused("view_only", message_key="dashboards.view_only")
        return dashboard, card
