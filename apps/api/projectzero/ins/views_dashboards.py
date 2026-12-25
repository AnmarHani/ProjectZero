# SPDX-License-Identifier: AGPL-3.0-only

from contextlib import nullcontext

from django.db import transaction
from django.db.models import Prefetch, prefetch_related_objects
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.settings import api_settings

from projectzero.core import i18n
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.views import PzAPIView
from projectzero.ins import dashboards, ready_made, spec, starters
from projectzero.ins.dashboard_models import Card, Dashboard, Pin
from projectzero.org import changes
from projectzero.org.models import Department, Team
from projectzero.org.views.grants import Entry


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


class DashboardQuery(serializers.Serializer):
    tab = serializers.ChoiceField(["all", "mine", "shared", "ready_made"], default="all")


class DashboardCopy(serializers.Serializer):
    name = Names(required=False)


class NewDashboard(serializers.Serializer):
    name = Names()
    starter = serializers.ChoiceField(list(starters.STARTERS), allow_null=True, required=False)


class DashboardChange(serializers.Serializer):
    name = Names(required=False)
    description = serializers.CharField(max_length=255, allow_blank=True, required=False)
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


def _invalid_card(path, code):
    return Invalid("invalid_card", {"path": path, "code": code}, message_key="dashboards.invalid_card")


def _check_members(dashboard, members, card):
    """Checked under the dashboard lock, so two groups cannot claim the same widget."""
    available = {str(pk) for pk in dashboard.cards.exclude(kind="group").values_list("id", flat=True)}
    groups = dashboard.cards.filter(kind="group")
    if card:
        groups = groups.exclude(id=card.id)
    for group in groups.values_list("spec", flat=True):
        available.difference_update(group["members"])
    if not available.issuperset(members):
        raise _invalid_card("spec.members", "invalid")


def _card_body(dashboard, data, card=None):
    """The checked values of a new card, or of those that change."""
    body = CardBody(data=data, partial=card is not None)
    if not body.is_valid():
        path, code = _first_problem(_codes(body))
        raise _invalid_card(".".join(path), code)
    values = dict(body.validated_data)
    kind = values.get("kind", card and card.kind)
    if card and (kind == "group") != (card.kind == "group"):
        raise _invalid_card("kind", "invalid_choice")
    if kind == "group" and not values.get("title", card and card.title):
        raise _invalid_card("title", "blank")
    if "kind" in values or "spec" in values:
        values["spec"] = spec.check(kind, values.get("spec", card and card.spec))
        if kind == "group":
            _check_members(dashboard, values["spec"]["members"], card)
    return values


def _with_names():
    """The lines of both lists with what they are called, in the same few queries for any number of dashboards."""
    locale = i18n.current_locale()
    for column in ("view_audience", "edit_audience"):
        yield f"{column}__entries__user"
        yield Prefetch(f"{column}__entries__team", Team.objects.labelled(locale))
        yield Prefetch(f"{column}__entries__department", Department.objects.labelled(locale))


def _card(card):
    return {
        "id": card.id,
        "kind": card.kind,
        "title": card.title,
        "spec": card.spec,
        "layout": card.layout,
        "version": card.version,
    }


def _drawing(cards):
    """What a small picture of the dashboard needs: which widgets stand where, and no number and no filter of them."""
    groups = [card for card in cards if card.kind == "group"]
    # A section has a grid of its own. The picture shows what is above the first of them, or else the first.
    inside = {member for group in groups for member in group.spec["members"]}
    shown = [card for card in cards if card.kind != "group" and str(card.id) not in inside]
    if not shown and groups:
        shown = [card for card in cards if str(card.id) in groups[0].spec["members"]]
    return [
        {
            "kind": card.kind,
            "display": card.spec.get("display"),
            "group": key if (key := (card.spec.get("group_by") or {}).get("key")) in COLOURED else None,
            "title": card.title,
            "layout": card.layout,
        }
        for card in _in_order(shown)
    ]


# Groups that have the same colours everywhere.
COLOURED = {"state_id", "state__group", "status", "priority", "labels__id"}


def _in_order(cards):
    return sorted(cards, key=lambda card: (card.layout["y"], card.layout["x"], card.created_at))


def _row(dashboard, user_id, locale, selected, source_projects, pinned, cards=None):
    """Who it is shared with is told only to who may change it: a team's name does not travel through a dashboard."""
    editable = dashboards.can_edit(user_id, dashboard, selected=selected)
    lists = {"view": dashboard.view_audience, "edit": dashboard.edit_audience}
    row = {
        "id": dashboard.id,
        "name": i18n.name(dashboard.name_en, dashboard.name_ar, locale),
        "description": dashboard.description,
        "is_pinned": pinned,
        "project": dashboard.project and {"id": dashboard.project_id, "label": dashboard.project.name},
        "source_projects": source_projects,
        "ready_made": dashboard.ready_made_key,
        "owner": dashboard.owner and {"id": dashboard.owner.id, "display_name": dashboard.owner.display_name},
        "sharing": {
            name: sorted(Entry(found.entries.all(), many=True).data, key=lambda entry: (entry["kind"], entry["label"]))
            if editable and found
            else []
            for name, found in lists.items()
        },
        "is_mine": dashboard.owner_id == user_id,
        "can_edit": editable,
        "can_publish": dashboard.owner_id == user_id and dashboards.can_publish(user_id, dashboard, selected),
        "is_shared": any(lists.values()),
        "owner_gone": dashboards.owner_gone(dashboard),
        "updated_at": dashboard.updated_at,
        "version": dashboard.version,
    }
    if dashboard.ready_made_key:
        row |= ready_made.about(dashboard.ready_made_key)
    if cards is None:
        saved = dashboard.cards.all()
        return row | {"card_count": len(saved), "drawing": _drawing(saved)}
    return row | {"filters": dashboard.filters, "cards": [_card(card) for card in _in_order(cards)]}


def _answer(request, dashboard_id, status=200):
    user_id = request.user.id
    dashboard = dashboards.get_for(user_id, dashboard_id)
    prefetch_related_objects([dashboard], *_with_names())
    cards = list(dashboard.cards.all())
    selected = dashboards.selections([dashboard], cards=cards)
    projects = dashboards.source_projects(user_id, selected)
    pinned = Pin.objects.filter(dashboard=dashboard, user=user_id).exists()
    row = _row(dashboard, user_id, i18n.current_locale(), selected[dashboard.id], projects[dashboard.id], pinned, cards)
    return Response(row, status=status)


def _changed(dashboard):
    """A grid that saves a layout it read before this answers `changed_elsewhere`."""
    dashboard.version += 1
    dashboard.save(update_fields=["version", "updated_at"])


class DashboardsView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        user_id, locale = request.user.id, i18n.current_locale()
        if "project" in request.query_params:
            raise _invalid_dashboard({"project": "invalid"})
        tab = _dashboard_body(DashboardQuery, request.query_params)["tab"]
        if tab == "ready_made":
            ready_made.ensure()
            found = Dashboard.objects.filter(ready_made_key__in=ready_made.offered(user_id), project=None)
        else:
            found = dashboards.visible_to(user_id).filter(ready_made_key=None)
            if tab == "mine":
                found = found.filter(owner=user_id)
            elif tab == "shared":
                found = found.filter(project=None).exclude(owner=user_id)
        found = list(found.select_related("owner", "project").prefetch_related("cards", *_with_names()))
        for page in found:
            ready_made.localize(page)
        selected = dashboards.selections(found, cards=[card for page in found for card in page.cards.all()])
        projects = dashboards.source_projects(user_id, selected)
        pins = set(Pin.objects.filter(user=user_id).values_list("dashboard_id", flat=True))
        rows = [_row(page, user_id, locale, selected[page.id], projects[page.id], page.id in pins) for page in found]
        rows.sort(key=lambda row: (row.get("order", 0), not row["is_mine"], row["name"]["label"].lower()))
        return Response({"results": rows})

    def post(self, request):
        values = _dashboard_body(NewDashboard, request.data)
        if request.data.get("project") is not None:
            raise _invalid_dashboard({"project": "invalid"})
        with transaction.atomic():
            names = values["name"]
            dashboard = Dashboard.objects.create(
                owner=request.user,
                name_en=names["en"],
                name_ar=names["ar"],
            )
            if values.get("starter"):
                starters.add(dashboard, values["starter"], i18n.locale_of(request.user))
        return _answer(request, dashboard.id, status=201)


class DashboardCopyView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request, dashboard_id):
        with transaction.atomic():
            source = dashboards.get_for(request.user.id, dashboard_id, lock=True)
            values = _dashboard_body(DashboardCopy, request.data)
            dashboard = dashboards.copy_to(source, request.user, values.get("name"))
        return _answer(request, dashboard.id, status=201)


class DashboardView(PzAPIView):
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
            withdrawing = dashboard.owner_id == user.id and data == {"sharing": {"view": [], "edit": []}}
            if not withdrawing and not dashboards.can_edit(user.id, dashboard):
                raise Refused("view_only", message_key="dashboards.view_only")
            if "sharing" in data and dashboard.owner_id != user.id:
                raise Refused("owner_only", message_key="dashboards.owner_only")
            values = _dashboard_body(DashboardChange, data)
            if "version" in values and values["version"] != dashboard.version:
                raise Conflict("changed_elsewhere", message_key="dashboards.changed_elsewhere")
            if "name" in values:
                dashboard.name_en, dashboard.name_ar = values["name"]["en"], values["name"]["ar"]
            if "description" in values:
                dashboard.description = values["description"]
            if "filters" in values:
                dashboard.filters = values["filters"]
            if "sharing" in values:
                dashboards.share(dashboard, values["sharing"]["view"], values["sharing"]["edit"])
            if "sharing" in values or "filters" in values:
                dashboards.check_publication(user.id, dashboard)
            if "layout" in values:
                _move(dashboard, values["layout"])
                dashboard.version += 1
            dashboard.save()
        return _answer(request, dashboard_id)

    def delete(self, request, dashboard_id):
        user_id = request.user.id
        with transaction.atomic():
            dashboard = dashboards.get_for(user_id, dashboard_id, lock=True)
            if dashboard.project_id or dashboard.ready_made_key:
                if not dashboards.can_edit(user_id, dashboard):
                    raise Refused("view_only", message_key="dashboards.view_only")
            elif dashboard.owner_id != user_id and not dashboards.may_take_over(user_id, dashboard):
                raise Refused("owner_only", message_key="dashboards.owner_only")
            dashboard.delete()
        return Response(status=204)


class DashboardPinView(PzAPIView):
    """Keeps a dashboard at the top of the reader's own list. It changes nothing for anybody else."""

    access_rule = "signed_in"

    def put(self, request, dashboard_id):
        Pin.objects.get_or_create(dashboard=dashboards.get_for(request.user.id, dashboard_id), user=request.user)
        return Response(status=204)

    def delete(self, request, dashboard_id):
        Pin.objects.filter(dashboard=dashboards.get_for(request.user.id, dashboard_id), user=request.user).delete()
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


class CardsView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request, dashboard_id):
        with transaction.atomic():
            dashboard = _editable(request.user.id, dashboard_id)
            values = _card_body(dashboard, request.data)
            dashboards.check_publication(request.user.id, dashboard, card_spec=values["spec"])
            if dashboard.cards.count() >= dashboards.MOST_CARDS:
                raise Conflict(
                    "too_many_cards", {"most": dashboards.MOST_CARDS}, message_key="dashboards.too_many_cards"
                )
            card = dashboard.cards.create(**values)
            _changed(dashboard)
        return Response(_card(card), status=201)


class CardView(PzAPIView):
    access_rule = "signed_in"

    def patch(self, request, dashboard_id, card_id):
        with transaction.atomic():
            dashboard, card = self._card(request, dashboard_id, card_id)
            values = _card_body(dashboard, request.data, card)
            if "spec" in values:
                dashboards.check_publication(request.user.id, dashboard, card_spec=values["spec"])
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
            if card.kind != "group":
                group = dashboard.cards.filter(kind="group", spec__members__contains=[str(card.id)]).first()
                if group:
                    group.spec["members"].remove(str(card.id))
                    group.version += 1
                    group.save(update_fields=["spec", "version", "updated_at"])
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
