# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import i18n
from orgdesk.core.errors import NotFound
from orgdesk.core.permissions import ORGANIZATION
from orgdesk.core.place import given
from orgdesk.core.views import OdAPIView
from orgdesk.items import definitions, field_access, fields, formulas
from orgdesk.items.field_models import Field
from orgdesk.org.views.grants import Place


class Texts(serializers.Serializer):
    """How long they may be is asked in `definitions`, which names the key that has to be put right."""

    en = serializers.CharField(allow_blank=True)
    ar = serializers.CharField(allow_blank=True)


class Config(serializers.Serializer):
    currency = serializers.CharField(required=False, allow_blank=True)
    # How long it may be is asked by the formula checker, which says where it is too long.
    source = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)


class Option(serializers.Serializer):
    id = serializers.UUIDField(required=False, allow_null=True)
    label = Texts()
    color = serializers.RegexField(r"^#[0-9A-Fa-f]{6}$", allow_blank=True, default="")


class Change(serializers.Serializer):
    type = serializers.CharField(required=False)
    name = Texts(required=False)
    help = Texts(required=False)
    required = serializers.BooleanField(required=False)
    default = serializers.JSONField(required=False, allow_null=True)
    config = Config(required=False)
    options = Option(many=True, required=False)
    view_roles = serializers.ListField(child=serializers.UUIDField(), required=False)
    edit_roles = serializers.ListField(child=serializers.UUIDField(), required=False)


class Where(serializers.Serializer):
    scope = Place()


class NewField(Change):
    type = serializers.CharField()
    name = Texts()


def _row(field, locale, *, can_edit, with_roles):
    roles = field.roles.all() if with_roles else ()
    return {
        "id": field.id,
        "key": f"customproperty_{field.id}",
        "type": field.type,
        "scope": {
            "kind": field.scope_type,
            "id": field.project_id or field.department_id or field.item_type_id,
        },
        "name": i18n.name(field.name_en, field.name_ar, locale),
        "help": i18n.name(field.help_en, field.help_ar, locale),
        "required": field.required,
        "default": field.default,
        "config": _config(field, locale),
        "options": [
            {
                "id": option.id,
                "label": i18n.name(option.name_en, option.name_ar, locale),
                "color": option.color,
                "archived": option.archived,
            }
            for option in (field.options.all() if field.type in definitions.WITH_OPTIONS else ())
        ],
        "view_roles": [row.role_id for row in roles if row.can_view],
        "edit_roles": [row.role_id for row in roles if row.can_edit],
        "can_edit": can_edit,
        "hidden_at": field.hidden_at,
        "purge_at": field.purge_at,
    }


def _config(field, locale):
    """A formula is shown with the names that its fields have now, because it keeps their IDs."""
    if field.type not in fields.COMPUTED:
        return field.config
    return {**field.config, "source": formulas.source_of(field, locale)}


def _answer(request, field_id, status=200):
    """One field as who manages it sees it."""
    field = field_access.with_details(Field.objects).get(id=field_id)
    can_edit = str(field.id) in field_access.editable_ids(request.user.id, field.place)
    return Response(_row(field, i18n.current_locale(), can_edit=can_edit, with_roles=True), status=status)


def _body(serializer, request):
    body = serializer(data=request.data)
    body.is_valid(raise_exception=True)
    return body.validated_data


class FieldsView(OdAPIView):
    access_rule = "custom"

    def get(self, request):
        place, user_id = given(request.query_params.get("place")), request.user.id
        manage = request.query_params.get("manage") == "1"
        if not (field_access.may_manage if manage else field_access.may_list)(user_id, place):
            raise NotFound()
        found = (
            field_access.manageable(user_id, place) if manage else field_access.visible_fields(user_id, place).values()
        )
        editable, locale = field_access.editable_ids(user_id, place), i18n.current_locale()
        return Response(
            {
                "results": [
                    _row(field, locale, can_edit=str(field.id) in editable, with_roles=manage) for field in found
                ],
                "can_manage": {
                    "organization": field_access.may_manage(user_id, {ORGANIZATION: True}),
                    "here": field_access.may_manage(user_id, place),
                },
            }
        )

    def post(self, request):
        """Refused before anything else is looked at, so the answer does not tell which places exist."""
        place = _body(Where, request)["scope"]
        if not field_access.may_manage(request.user.id, place):
            raise NotFound()
        field = definitions.create(request.user, place, _body(NewField, request))
        return _answer(request, field.id, status=201)


class _OneField(OdAPIView):
    """For whoever manages the fields of its place. For all others it does not exist."""

    access_rule = "custom"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.field = get_object_or_404(Field.objects.select_related("item_type"), id=kwargs["field_id"])
        if not field_access.may_manage(request.user.id, self.field.place):
            raise NotFound()


class FieldView(_OneField):
    def patch(self, request, field_id):
        definitions.update(request.user, self.field, _body(Change, request))
        return _answer(request, field_id)

    def delete(self, request, field_id):
        definitions.hide(request.user, self.field, confirmed=request.query_params.get("confirm") == "1")
        return _answer(request, field_id)


class RestoreFieldView(_OneField):
    def post(self, request, field_id):
        definitions.restore(request.user, self.field)
        return _answer(request, field_id)
