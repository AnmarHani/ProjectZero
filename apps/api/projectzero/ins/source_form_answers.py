# SPDX-License-Identifier: AGPL-3.0-only

"""One row for each answer to a form that the reader may read the answers of. Who answered what stays with the form."""

from types import SimpleNamespace

from django.db.models import Count, F, FloatField, Q, Value
from django.db.models.functions import Cast
from rest_framework.exceptions import ValidationError

from projectzero.core.errors import Invalid
from projectzero.forms import access, summary
from projectzero.forms.form_models import Answer, Form
from projectzero.ins import sources
from projectzero.ins.source_filters import DATE_LOOKUPS, UUID_LOOKUPS, date_condition, uuid_condition
from projectzero.ins.sources import DateDef, GroupDef, MeasureDef
from projectzero.items.query.backend import PzFilterBackend
from projectzero.org.access import scoped
from plane.utils.filters import IssueFilterSet


def readable(viewer_id):
    """An anonymous form shows its answers from the fifth one on, five together, here as on its own page."""
    answers = Answer.objects.filter(form__in=access.visible_to(viewer_id), held=False)
    enough = answers.filter(anonymous=True).values("form").annotate(sent=Count("id")).filter(sent__gte=summary.FEWEST)
    return answers.filter(Q(anonymous=False) | Q(form__in=enough.values("form")))


def _labels(_key, values, viewer_id, _locale):
    names = access.visible_to(viewer_id).filter(id__in=values).values_list("id", "name")
    return {id: (name, None) for id, name in names}


class _AnswerFilters(PzFilterBackend):
    def _read(self, key, value, plane):
        for name, lookups in (("form", UUID_LOOKUPS), ("answered_on", DATE_LOOKUPS)):
            suffix = key.removeprefix(name)
            if key.startswith(name) and suffix in lookups:
                if name == "form":
                    return uuid_condition("form_id", suffix, value, self.user_id)
                return date_condition("day", suffix, value, instants=False)
        if key not in self.ignored:
            self.ignored.append(key)
        return None


def apply_filter(rows, tree, viewer_id):
    backend = _AnswerFilters(viewer_id)
    view = SimpleNamespace(filterset_class=IssueFilterSet)
    try:
        filtered = backend.filter_queryset(None, rows, view, filter_data=tree)
    except ValidationError as error:
        raise Invalid("invalid_filter", error.detail) from None
    return filtered, backend.ignored


def format_rows(rows, _viewer_id):
    found = list(rows.values_list("pk", "form_id", "day"))
    names = dict(Form.objects.filter(id__in={form for _, form, _ in found}).values_list("id", "name"))
    return [
        {"id": pk, "kind": "form_answer", "form_id": form, "name": names[form], "answered_on": day}
        for pk, form, day in found
    ]


scoped.register_source("form_answers", readable)
sources.register(
    "form_answers",
    groups={"form": GroupDef(lambda rows, alias: rows.annotate(**{alias: F("form_id")}))},
    dates={"answered_on": DateDef(lambda: F("day"), instants=False)},
    measures={
        "answer_score": MeasureDef(lambda *_: F("score"), label_key="dashboards.measure.answer_score"),
        "fill_minutes": MeasureDef(
            lambda *_: Cast(F("seconds"), FloatField()) / Value(60.0), label_key="dashboards.measure.fill_minutes"
        ),
    },
    labels=_labels,
    apply_filter=apply_filter,
    custom_fields=False,
    format_rows=format_rows,
    order_by=("-day", "pk"),
)
