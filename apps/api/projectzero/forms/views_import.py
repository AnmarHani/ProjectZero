# SPDX-License-Identifier: AGPL-3.0-only

import json

from rest_framework import serializers
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from projectzero.auto.flow import connections
from projectzero.auto.registry import Bad
from projectzero.core import i18n, sheets
from projectzero.core.errors import Invalid
from projectzero.core.permissions import ORG_SETTINGS_MANAGE, ORGANIZATION
from projectzero.core.views import PzAPIView
from projectzero.forms import access, from_sheet, google
from projectzero.forms.views_forms import _answer, _checked
from projectzero.items.imports import cells
from projectzero.org import access as rights


class ColumnChoice(serializers.Serializer):
    at = serializers.IntegerField(min_value=0, max_value=sheets.MOST_COLUMNS)
    type = serializers.ChoiceField([*from_sheet.KINDS, from_sheet.SKIP, from_sheet.SENT])
    order = serializers.ChoiceField(cells.ORDERS, required=False, allow_null=True)


class SheetFile(serializers.Serializer):
    file = serializers.FileField()
    sheet = serializers.CharField(max_length=100, required=False)
    # JSON, because it comes along with a file.
    columns = serializers.CharField(max_length=20_000, required=False)
    title = serializers.CharField(max_length=300, required=False, allow_blank=True)
    answers = serializers.BooleanField(default=False)


class Address(serializers.Serializer):
    address = serializers.CharField(max_length=500)
    answers = serializers.BooleanField(default=False)
    keeps_on = serializers.BooleanField(default=False)


def _file(request):
    """`(what was sent, the table in the file, what the person chose for its columns)`"""
    given = _checked(SheetFile, request.data)
    try:
        chosen = json.loads(given.get("columns") or "[]")
    except ValueError:
        chosen = None
    body = ColumnChoice(data=chosen, many=True)
    if not isinstance(chosen, list) or not body.is_valid():
        raise Invalid("invalid_settings", {"fields": {"columns": "invalid"}}, message_key="forms.invalid_settings")
    wanted = {each["at"]: each for each in body.validated_data}
    return given, sheets.read(given["file"], sheet=given.get("sheet")), wanted


class SheetLookView(PzAPIView):
    """What would be made of a file. Nothing is kept."""

    access_rule = "signed_in"
    parser_classes = [MultiPartParser]

    def post(self, request):
        given, sheet, wanted = _file(request)
        return Response(from_sheet.look(sheet, given["file"].name, i18n.locale_of(request.user), wanted))


class SheetImportView(PzAPIView):
    access_rule = "signed_in"
    parser_classes = [MultiPartParser]

    def post(self, request):
        given, sheet, wanted = _file(request)
        locale = i18n.locale_of(request.user)
        title = given.get("title") or from_sheet.title(given["file"].name)
        form = from_sheet.make(request.user, sheet, title, locale, wanted, with_answers=given["answers"])
        return _answer(request, form.id, status=201)


class GoogleView(PzAPIView):
    """The person's own Google account, for taking over their forms."""

    access_rule = "signed_in"

    def get(self, request):
        can_set_up = rights.can(request.user.id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True})
        return Response(google.state(request.user) | {"can_set_up": can_set_up})

    def post(self, request):
        """The address at Google where the person signs in."""
        try:
            return Response({"url": connections.sign_in_own(request.user, google.ACCOUNT)})
        except Bad as bad:
            raise google.refused(bad) from None

    def delete(self, request):
        """Forget the account. What was taken over stays, and nothing new arrives."""
        connections.forget_own(request.user, google.ACCOUNT)
        return Response(status=204)


class GoogleLookView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request):
        return Response(google.look(request.user, _checked(Address, request.data)["address"]))


class GoogleImportView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request):
        given = _checked(Address, request.data)
        form = google.take(request.user, given["address"], with_answers=given["answers"], keeps_on=given["keeps_on"])
        return _answer(request, form.id, status=201)


class FormGoogleView(PzAPIView):
    """New answers from Google Forms for one form: look now, or not any more."""

    access_rule = "signed_in"

    def post(self, request, form_id):
        form = access.get_for(request.user.id, form_id, change=True)
        google.look_now(form)
        return _answer(request, form.id)

    def delete(self, request, form_id):
        form = access.get_for(request.user.id, form_id, change=True)
        google.stop(form)
        return _answer(request, form.id)
