# SPDX-License-Identifier: AGPL-3.0-only

"""`POST templates/rules/check/`: what a date rule of a template says, as the editor types it (design 11.14, "Dates").

The editor never reads a rule itself. It sends the text with what the template holds (its variables, the numbers of
its work items and its cycles) and gets back the problems with where they are, the rule as it is stored, the sentence
of the date picker when the rule is one the picker makes, what it reads, and its result for the sample values. Nothing
is saved and nothing of the organization is read but the day, so anyone signed in may ask.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import i18n
from orgdesk.core.views import OdAPIView
from orgdesk.items.formula import Env, check, evaluate, kinds, to_text
from orgdesk.items.formula.check import TemplateNames, Variable
from orgdesk.items.formula.problems import TEMPLATE
from orgdesk.items.formula.text import describe
from orgdesk.proj.tpl import payload


class Names(serializers.Serializer):
    en = serializers.CharField(max_length=255, allow_blank=True, default="")
    ar = serializers.CharField(max_length=255, allow_blank=True, default="")


class RuleVariable(serializers.Serializer):
    key = serializers.RegexField(rf"^{payload.KEY}$")
    type = serializers.ChoiceField(payload.VARIABLE_TYPES)
    name = Names(required=False)


class RuleCycle(serializers.Serializer):
    n = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=255, allow_blank=True, required=False, default="")


class Sample(serializers.Serializer):
    today = serializers.DateField(required=False)
    start = serializers.DateField(required=False)
    values = serializers.DictField(required=False, default=dict)
    # The dates of work items and cycles, by `#3.due` or `cycle1.end`, for a rule that reads them.
    dates = serializers.DictField(child=serializers.DateField(), required=False, default=dict)


class RuleCheck(serializers.Serializer):
    rule = serializers.CharField(allow_blank=True, trim_whitespace=False, max_length=10_000)
    variables = RuleVariable(many=True, required=False, default=list, max_length=payload.MOST_VARIABLES)
    items = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, default=list, max_length=payload.MOST_ITEMS
    )
    cycles = serializers.ListField(child=serializers.JSONField(), required=False, default=list, max_length=50)
    sample = Sample(required=False, default=dict)
    # A field's rule may give a number; a date of a work item, a cycle or a variable gives a date.
    wants = serializers.ChoiceField(("date", "any"), required=False, default="date")


def _cycles(given):
    """Cycles as their numbers, or as `{n, name}` so the sentence can name them."""
    found = {}
    for one in given:
        row = RuleCycle(data=one if isinstance(one, dict) else {"n": one})
        row.is_valid(raise_exception=True)
        found[row.validated_data["n"]] = row.validated_data["name"]
    return found


def _value(type_, value):
    """A sample value as a rule reads it, or None when it is not one of its type."""
    try:
        if type_ == kinds.T_DATE:
            return date.fromisoformat(value) if isinstance(value, str) else None
        if type_ == kinds.T_NUMBER:
            return None if isinstance(value, bool) else Decimal(str(value))
        if type_ == kinds.T_CHECKBOX:
            return value if isinstance(value, bool) else None
        if type_ == kinds.T_TEXT:
            return value if isinstance(value, str) else None
    except (ValueError, InvalidOperation):
        return None
    return None


def _shown(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")
    return value


def _input(read):
    return {"kind": read.kind, "id": read.id}


class RuleCheckView(OdAPIView):
    access_rule = "signed_in"

    def post(self, request):
        body = RuleCheck(data=request.data)
        body.is_valid(raise_exception=True)
        given, locale = body.validated_data, i18n.current_locale()
        cycles = _cycles(given["cycles"])
        labels, variables = {}, []
        for one in given["variables"]:
            names = one.get("name") or {"en": "", "ar": ""}
            labels[("var", one["key"])] = i18n.label(names["en"], names["ar"], locale) or None
            variables.append(
                Variable(one["key"], labels[("var", one["key"])] or one["key"], payload.RULE_TYPES.get(one["type"]))
            )
        for n, name in cycles.items():
            labels[("cycle", f"cycle{n}")] = name or None
        names = TemplateNames(variables, items=given["items"], cycles=[f"cycle{n}" for n in cycles])
        checked = check(given["rule"], dialect=TEMPLATE, names=names)
        problems = checked.problems
        if given["wants"] == "any":
            problems = [problem for problem in problems if problem.code != "rule_needs_date"]
        answer = {
            "ok": not problems,
            "sentence": None,
            "canonical": None,
            "result": None,
            "depends_on": [_input(read) for read in checked.inputs],
            "errors": [problem.as_json(locale) for problem in problems],
        }
        if problems or checked.tree is None:
            return Response(answer)

        def name_of(kind, key):
            return labels.get((kind, key))

        answer["sentence"] = describe(checked.tree, name_of, locale)
        answer["canonical"] = to_text(checked.tree, None)
        answer["result"] = self.sample(checked, names, given["sample"])
        return Response(answer)

    @staticmethod
    def sample(checked, names, sample):
        today = sample.get("today") or timezone.localdate()
        values = {
            key: _value(variable.type, sample["values"][key])
            for key, variable in names.variables.items()
            if key in sample.get("values", {}) and variable.type is not None
        }
        dates = {}
        for key, value in sample.get("dates", {}).items():
            if key.startswith("#"):
                dates[("item", key[1:])] = value
            else:
                dates[("cycle", key)] = value
        # The organization's working days come with the calendar of TK-250; until then a rule counts Sunday to
        # Thursday, as the first calendar does.
        env = Env(
            today=today,
            dialect=TEMPLATE,
            start=sample.get("start") or today,
            variables={key: value for key, value in values.items() if value is not None},
            dates=dates,
        )
        # A rule that may give any type has the type of its tree, since the check asked it for a date.
        result = evaluate(checked.tree, checked.type or kinds.Type.parse(checked.tree["t"]), env)
        return _shown(result.value) if result.ok else None
