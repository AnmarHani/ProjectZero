# SPDX-License-Identifier: AGPL-3.0-only

from django.http import HttpResponse
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response

from projectzero.core import i18n, sheets
from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from projectzero.core.views import PzAPIView
from projectzero.items import exports
from projectzero.items.import_models import TaskImport
from projectzero.items.imports import cells, plan as plans, work
from projectzero.items.imports.offer import group_of
from projectzero.org import access
from plane.db.models import Issue, Project

PREVIEWED = 50
SAMPLES = 3
# More than a person reads in a window. The file with the problems holds all of them.
MOST_SHOWN = 100
# A file with more names that nobody knows has another column in this place.
MOST_NAMES = 300
State = TaskImport.State


class PerColumn(serializers.DictField):
    """`{"0": …}`, by the place of the column in the file."""

    def to_internal_value(self, data):
        found = super().to_internal_value(data)
        if not all(key.isascii() and key.isdigit() and len(key) < 4 for key in found):
            raise serializers.ValidationError("Not a column", code="invalid")
        return {int(key): value for key, value in found.items()}


class Options(serializers.Serializer):
    sheet = serializers.CharField(required=False, allow_null=True, max_length=255)
    encoding = serializers.ChoiceField(required=False, allow_null=True, choices=list(sheets.ENCODINGS))
    separator = serializers.ChoiceField(required=False, allow_null=True, choices=sheets.SEPARATORS)
    # Without them, the columns are matched by their names.
    columns = PerColumn(required=False, allow_null=True, child=serializers.CharField(max_length=100))
    dates = PerColumn(required=False, default=dict, child=serializers.ChoiceField(choices=cells.ORDERS))
    values = PerColumn(
        required=False,
        default=dict,
        child=serializers.DictField(child=serializers.CharField(allow_blank=True, max_length=100)),
    )

    def validate_columns(self, columns):
        if columns and len(set(columns.values())) < len(columns):
            raise serializers.ValidationError("A field takes one column", code="unique")
        return columns


class Start(Options):
    leave_out = serializers.BooleanField(default=False)
    automations = serializers.BooleanField(default=False)


class _ImportView(PzAPIView):
    """Imports are for whoever may add work items to the project, and each is known to its own person alone. To others a
    project they cannot open is not there."""

    access_rule = "custom"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not access.can(request.user.id, PROJECT_ITEMS_WRITE, {PROJECT: kwargs["project_id"]}):
            is_open = access.readable(request.user.id)[0].filter(id=kwargs["project_id"]).exists()
            raise Refused() if is_open else NotFound()

    def one(self, request, project_id, import_id, *states):
        found = work.mine(request.user, project_id).select_related("person", "project", "file").filter(id=import_id)
        found = found.filter(state__in=states).first() if states else found.first()
        if found is None or found.project.archived_at:
            raise NotFound()
        return found

    def given(self, request, serializer):
        body = serializer(data=request.data)
        body.is_valid(raise_exception=True)
        return body.validated_data


class ImportsView(_ImportView):
    parser_classes = [MultiPartParser, JSONParser]

    def get(self, request, project_id):
        return Response({"results": [shape(one) for one in work.recent(request.user, project_id)]})

    def post(self, request, project_id):
        """Takes the file and answers with what it would become when its columns are matched by their names."""
        upload = request.FILES.get("file")
        if upload is None:
            raise Invalid()
        project = Project.objects.filter(id=project_id, archived_at=None).first()
        if project is None:
            raise NotFound()
        one = work.begin(request.user, project, upload)
        return Response(reviewed(one, work.review(one, {})), status=201)


class ImportView(_ImportView):
    def get(self, request, project_id, import_id):
        return Response(shape(self.one(request, project_id, import_id)))


class ReviewView(_ImportView):
    def post(self, request, project_id, import_id):
        one = self.one(request, project_id, import_id)
        return Response(reviewed(one, work.review(one, self.given(request, Options))))


class StartView(_ImportView):
    def post(self, request, project_id, import_id):
        one = self.one(request, project_id, import_id)
        return Response(shape(work.start(one, self.given(request, Start))))


class UndoView(_ImportView):
    def post(self, request, project_id, import_id):
        return Response(shape(work.undo(self.one(request, project_id, import_id))))


class ProblemsView(_ImportView):
    """Every problem as a CSV file, to work through next to the file itself."""

    def get(self, request, project_id, import_id):
        one = self.one(request, project_id, import_id)
        locale = i18n.locale_of(request.user)
        if one.state == State.DRAFT:
            plan = work.plan_of(one, work.options_of(one))
            found = [work.as_json(problem) for row in plan.rows for problem in row.problems]
        else:
            found = one.problems
        head = [_t(f"problems.{name}", locale) for name in ("row", "column", "value", "problem")]
        rows = [
            [problem["row"] or None, _column_name(one, problem["column"]), problem["value"], _message(problem, locale)]
            for problem in found
        ]
        content, content_type, _ = exports.write(exports.Export(headers=head, rows=rows, locale=locale), "csv")
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = content_disposition_header(True, f"{_t('problems.file', locale)}.csv")
        response["Cache-Control"] = "no-store"
        return response


def shape(one):
    """An import as its person sees it."""
    locale = i18n.locale_of(one.person)
    until = work.undo_until(one)
    return {
        "id": one.id,
        "state": one.state,
        "file_name": one.file_name,
        "counts": one.counts,
        "created_at": one.created_at,
        "finished_at": one.finished_at,
        "undo_until": until,
        "problems": [_problem(one, problem, locale) for problem in one.problems[:MOST_SHOWN]],
        "problem_count": len(one.problems),
        "kept": _kept(one) if one.state == State.UNDONE else [],
    }


def _kept(one):
    rows = Issue.issue_objects.filter(id__in=one.rows.filter(kept=True).values("issue")).select_related("project")
    return [
        {"id": item.id, "ref": f"{item.project.identifier}-{item.sequence_id}", "name": item.name}
        for item in rows.order_by("sequence_id")[:MOST_SHOWN]
    ]


def reviewed(one, plan):
    """What the window shows of a file that is not imported yet."""
    sheet, offer, locale = plan.sheet, plan.offer, plan.offer.locale
    problems = [problem for row in plan.rows for problem in row.problems]
    # What stops a row stands before what is only worth knowing.
    problems.sort(key=lambda problem: problem.is_warning)
    ready = plan.ready
    shown = [(column, field) for column, field in sorted(plan.columns.items())]
    return {
        **shape(one),
        "sheet": {
            "kind": sheet.kind,
            "sheets": sheet.sheets,
            "sheet": sheet.sheet,
            "encoding": sheet.encoding,
            "separator": sheet.separator,
        },
        "columns": [
            {
                "index": index,
                "name": _column_name(one, index),
                "samples": _samples(sheet, index),
                "field": plan.columns[index].key if index in plan.columns else None,
                "date_order": plan.orders.get(index),
                "asks_order": index in plan.asked,
            }
            for index in range(len(sheet.names))
        ],
        "fields": [{"key": one.key, "label": one.label, "is_custom": bool(one.field)} for one in offer.fields.values()],
        "unknown": [
            {
                "column": column,
                "field": plan.columns[column].key,
                "value": name,
                "rows": count,
                "can_make": plan.may_make(column, name),
                "group": group_of(name) if plan.columns[column].key == "state" else None,
            }
            for (column, name), count in plan.named.most_common(MOST_NAMES)
        ],
        "choices": {
            field.key: [{"id": choice.id, "label": choice.label} for choice in offer.choices[field.key].values()]
            for column, field in shown
            if field.has_choices and any(at == column for at, _ in plan.named)
        },
        "preview": {
            "columns": [column for column, _ in shown],
            "rows": [
                {
                    "row": row.number,
                    "cells": [_short(row.shown.get(field.key, "")) for _, field in shown],
                    "wrong": row.is_wrong,
                    "wrong_columns": [problem.column for problem in row.problems if not problem.is_warning],
                }
                for row in plan.rows[:PREVIEWED]
            ],
        },
        "row_counts": {"all": len(plan.rows), "ready": len(ready)},
        "problems": [_problem(one, work.as_json(problem), locale) for problem in problems[:MOST_SHOWN]],
        "problem_count": len(problems),
        "has_title": plan.has_title,
    }


def _samples(sheet, column):
    found = []
    for row in sheet.rows:
        if (text := _short(cells.text(row.cells[column]))) and text not in found:
            found.append(text)
        if len(found) == SAMPLES:
            break
    return found


def _short(text):
    return text if len(text) <= 200 else text[:199] + "…"


def _problem(one, problem, locale):
    return {
        "row": problem["row"] or None,
        "column": _column_name(one, problem["column"]),
        "message": _message(problem, locale),
        "value": problem["value"],
        "is_warning": problem["code"] in plans.WARNINGS,
    }


def _column_name(one, column):
    return "" if column is None else one.mapping.get("names", {}).get(str(column), "")


def _message(problem, locale):
    for feature, key in (("imports", f"problem.{problem['code']}"), ("fields", f"errors.{problem['code']}")):
        if key in i18n.catalogue(locale, feature):
            return i18n.t(f"{feature}.{key}", locale)
    return i18n.t("imports.problem.not_made", locale)


def _t(name, locale):
    return i18n.t(f"imports.{name}", locale)
