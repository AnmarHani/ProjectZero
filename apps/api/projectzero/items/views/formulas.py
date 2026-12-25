# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.core.views import PzAPIView
from projectzero.items import field_access, fields, formulas
from projectzero.items.field_models import Field
from projectzero.items.formula import kinds
from projectzero.items.formula.functions import FUNCTIONS
from projectzero.items.formula.problems import FIELD
from projectzero.org.views.grants import Place


class Check(serializers.Serializer):
    source = serializers.CharField(allow_blank=True, trim_whitespace=False)
    scope = Place()
    # The formula field being changed, which its formula may not read.
    field_id = serializers.UUIDField(required=False, allow_null=True)
    sample_item = serializers.UUIDField(required=False, allow_null=True)


class CheckFormulaView(PzAPIView):
    """`POST /api/pz/formulas/check/`: what is wrong with a formula while it is typed, its type, and its result on a
    sample item. For whoever manages the fields of the place. Saves nothing."""

    access_rule = "custom"

    def post(self, request):
        body = Check(data=request.data)
        body.is_valid(raise_exception=True)
        given, user_id, locale = body.validated_data, request.user.id, i18n.current_locale()
        place = given["scope"]
        if not field_access.may_manage(user_id, place):
            raise NotFound()
        own_id = None
        if given.get("field_id"):
            field = Field.objects.filter(id=given["field_id"], type__in=fields.COMPUTED).first()
            if field is None or field.place != place:
                raise NotFound()
            own_id = str(field.id)
        checked = formulas.check_at(user_id, place, given["source"], own_id=own_id)
        answer = {
            "ok": checked.ok,
            "result_type": str(checked.type) if checked.ok else None,
            "sample_result": None,
            "errors": [problem.as_json(locale) for problem in checked.problems],
        }
        if checked.ok and given.get("sample_item"):
            result = formulas.sample(user_id, checked, given["sample_item"])
            if result is not None:
                answer["sample_result"] = formulas.as_json(result, str(checked.type), locale)
        return Response(answer)


class FormulaFunctionsView(PzAPIView):
    """`GET /api/pz/formulas/functions/`: the functions and built-in inputs the formula editor offers."""

    access_rule = "signed_in"

    def get(self, request):
        locale = i18n.current_locale()
        texts = i18n.catalogue(locale, "formulas")
        return Response(
            {
                "functions": [
                    {
                        "name": name,
                        "signature": texts[f"fn.{name}.signature"],
                        "help": texts[f"fn.{name}.help"],
                        "example": texts[f"fn.{name}.example"],
                    }
                    for name, spec in FUNCTIONS.items()
                    if FIELD in spec.dialects
                ],
                "built_ins": [
                    {
                        "key": key,
                        "name": texts[f"input.{key}"],
                        "type": str(builtin.type),
                    }
                    for key, builtin in kinds.BUILTINS.items()
                ],
            }
        )
