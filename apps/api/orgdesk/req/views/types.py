# SPDX-License-Identifier: AGPL-3.0-only

from contextlib import contextmanager

from django.db.models import Prefetch
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import i18n
from orgdesk.core.errors import NotFound
from orgdesk.core.permissions import DEPARTMENT, DEPT_TYPES_MANAGE
from orgdesk.core.views import OdAPIView
from orgdesk.org import access, audience, changes, people, placement
from orgdesk.org.models import AudienceEntry, Department, Group
from orgdesk.org.views.grants import Entry, Reason
from orgdesk.req import chain, types
from orgdesk.req.models import RequestType

TYPES = RequestType.objects.select_related("item_type__issue_type", "current_version")


class Text(serializers.CharField):
    """Kept as it was typed. The page saves while a person writes and shows what was saved, so a space that is taken
    away would be missing before the next word."""

    def __init__(self, **kwargs):
        super().__init__(allow_blank=True, trim_whitespace=False, **kwargs)


class Texts(serializers.Serializer):
    en = Text()
    ar = Text()


class TypeName(serializers.Serializer):
    en = Text(max_length=types.LONGEST_TEXT)
    ar = Text(max_length=types.LONGEST_TEXT)


class Symbol(serializers.Serializer):
    name = serializers.CharField(max_length=50)
    color = serializers.RegexField(r"^#[0-9A-Fa-f]{6}$")


class Emoji(serializers.Serializer):
    value = serializers.CharField(max_length=50)


class Icon(serializers.Serializer):
    """Plane's `TLogoProps`, as its picker gives it: a symbol or an emoji."""

    in_use = serializers.ChoiceField(("icon", "emoji"))
    icon = Symbol(required=False)
    emoji = Emoji(required=False)

    def validate(self, icon):
        if icon.keys() != {"in_use", icon["in_use"]}:
            raise serializers.ValidationError("Needs what is in use and nothing else")
        return icon


class Row(serializers.Serializer):
    """The browser makes the key, and it never changes."""

    key = serializers.CharField(max_length=64)


class Option(Row):
    id = serializers.CharField(max_length=36, allow_null=True)
    label = Texts()


class Question(Row):
    field_id = serializers.CharField(max_length=36, allow_null=True)
    type = serializers.CharField()
    label = Texts()
    help = Texts()
    required = serializers.BooleanField()
    options = Option(many=True)


class Section(Row):
    title = Texts()
    questions = Question(many=True)


class Form(serializers.Serializer):
    sections = Section(many=True)


class Approver(serializers.Serializer):
    """A person or a group by ID, or a role that the request at hand gives to somebody."""

    kind = serializers.ChoiceField(("person", "group", "role"))
    id = serializers.UUIDField(required=False)
    role = serializers.ChoiceField(chain.ROLES, required=False)

    def validate(self, approver):
        """Whether the person or group is there is asked when the draft is published, because they can leave any day."""
        if approver.keys() != {"kind", "role" if approver["kind"] == "role" else "id"}:
            raise serializers.ValidationError("Needs an ID or a role")
        return {name: str(value) for name, value in approver.items()}


class Step(Row):
    name = Texts()
    rule = serializers.ChoiceField(chain.RULES)
    approvers = Approver(many=True, max_length=chain.MOST_APPROVERS)


class Chain(serializers.Serializer):
    steps = Step(many=True)


class Draft(serializers.Serializer):
    """`types.save_draft` looks at the content, so that it can name the row that has to be put right."""

    form = Form()
    chain = Chain()


class People(serializers.Serializer):
    requesters = Entry(many=True, required=False)
    resolvers = Entry(many=True, required=False)
    viewers = Entry(many=True, required=False)


class NewType(serializers.Serializer):
    name = TypeName()
    icon = Icon()
    folder = serializers.UUIDField(allow_null=True, default=None)


class TypeChange(Reason):
    name = TypeName(required=False)
    icon = Icon(required=False)
    draft = Draft(required=False)
    people = People(required=False)
    admins_can_read = serializers.BooleanField(required=False)


def _summary(type):
    en, ar = type.item_type.name_en, type.item_type.name_ar
    return {
        "id": type.id,
        "department_id": type.department_id,
        "name": i18n.name(en, ar, i18n.current_locale()),
        "icon": type.item_type.issue_type.logo_props,
        "state": type.state,
        "version": type.current_version and type.current_version.number,
        "unpublished_changes": types.has_unpublished_changes(type),
        "updated_at": type.updated_at,
    }


def _answer(type_id, status=200):
    type = get_object_or_404(TYPES.prefetch_related(*_entries()), id=type_id)
    lists = {name: getattr(type, column) for name, column in types.LISTS.items()}
    shown = {name: Entry(found.entries, many=True).data if found else [] for name, found in lists.items()}
    not_eligible = audience.members(type.resolver_audience) - types.resolvers(type)
    return Response(
        {
            **_summary(type),
            "draft": type.draft,
            "people": {
                **{name: sorted(rows, key=lambda row: (row["kind"], row["label"])) for name, rows in shown.items()},
                "resolvers_not_eligible": people.active()
                .filter(id__in=not_eligible)
                .order_by(Lower("display_name"))
                .values("id", "display_name"),
            },
            "admins_can_read": type.admins_can_read,
        },
        status=status,
    )


def _entries():
    """The lines of the three lists with their names. Whoever is deactivated is not listed until they come back."""
    locale = i18n.current_locale()
    entries = (
        AudienceEntry.objects.exclude(user__is_active=False)
        .select_related("user")
        .prefetch_related(
            Prefetch("group", Group.objects.labelled(locale)),
            Prefetch("department", Department.objects.labelled(locale)),
        )
    )
    return [Prefetch(f"{column}__entries", entries) for column in types.LISTS.values()]


class RequestTypesView(OdAPIView):
    access_rule = DEPT_TYPES_MANAGE

    def get(self, request, department_id):
        rows = [_summary(type) for type in TYPES.filter(department=department_id)]
        return Response({"results": sorted(rows, key=lambda row: row["name"]["label"].lower())})

    def post(self, request, department_id):
        body = NewType(data=request.data)
        body.is_valid(raise_exception=True)
        new = body.validated_data
        with changes.change(request.user) as ch:
            department = get_object_or_404(Department, id=department_id)
            folder = placement.check_add(request.user.id, "add_type", department_id, new["folder"])
            type = types.create(ch, department, **new | {"folder": folder})
        return _answer(type.id, status=201)


class _OneType(OdAPIView):
    """For whoever manages the types of its department. For all others it does not exist."""

    access_rule = "custom"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        department_id = RequestType.objects.filter(id=kwargs["type_id"]).values_list("department", flat=True).first()
        if not access.can(request.user.id, DEPT_TYPES_MANAGE, {DEPARTMENT: department_id}):
            raise NotFound()

    @contextmanager
    def _change(self, reason=None):
        with changes.change(self.request.user, reason) as ch:
            yield ch, get_object_or_404(TYPES, id=self.kwargs["type_id"])


class RequestTypeView(_OneType):
    def get(self, request, type_id):
        return _answer(type_id)

    def patch(self, request, type_id):
        """What is left out stays as it is."""
        body = TypeChange(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        with self._change(wanted.pop("reason", None)) as (ch, type):
            lists, draft = wanted.pop("people", {}), wanted.pop("draft", type.draft)
            types.update(ch, type, **wanted)
            types.save_draft(ch, type, draft)
            types.set_people(ch, type, **lists)
        return _answer(type_id)

    def delete(self, request, type_id):
        with self._change() as (ch, type):
            types.delete(ch, type)
        return Response(status=204)


class PublishView(_OneType):
    def post(self, request, type_id):
        body = Reason(data=request.data)
        body.is_valid(raise_exception=True)
        with self._change(body.validated_data.get("reason")) as (ch, type):
            types.publish(ch, type)
        return _answer(type_id)


class RetireView(_OneType):
    def post(self, request, type_id):
        with self._change() as (ch, type):
            types.retire(ch, type)
        return _answer(type_id)
