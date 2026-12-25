# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import re

from django.http import HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import branding
from projectzero.core.errors import NotFound
from projectzero.core.i18n import LOCALES
from projectzero.core.views import PzAPIView
from projectzero.ins import dashboard_pdf
from projectzero.items.exports import FIELD_PREFIX, FORMATS
from projectzero.org import service_accounts
from projectzero.proj import overview, report_content, reports
from projectzero.proj.client_views import OneProjectView
from projectzero.proj.report_models import REASON_LENGTH, Health, OverviewView, Report

COLUMN = re.compile(rf"(?:{'|'.join(report_content.COLUMNS)}|{FIELD_PREFIX}[0-9a-f-]{{36}})")
MOST_CARDS = 12


class ReportOptions(serializers.Serializer):
    """What the window "New report" sends, and what a report was made with."""

    kind = serializers.ChoiceField(Report.Kind.choices)
    title = serializers.CharField(max_length=160)
    locale = serializers.ChoiceField(LOCALES)
    size = serializers.ChoiceField(dashboard_pdf.SIZES, default="A4")
    orientation = serializers.ChoiceField(dashboard_pdf.ORIENTATIONS, default="portrait")
    to = serializers.DateField(allow_null=True, default=None)
    client = serializers.UUIDField(allow_null=True, default=None)
    sections = serializers.ListField(child=serializers.CharField(max_length=16), min_length=1, max_length=8)
    columns = serializers.ListField(child=serializers.RegexField(COLUMN), max_length=8, default=list)
    group = serializers.ChoiceField(report_content.GROUPS, default="module")
    cards = serializers.ListField(child=serializers.UUIDField(), max_length=MOST_CARDS, default=list)
    status_text = serializers.CharField(max_length=4000, allow_blank=True, default="")
    risks_text = serializers.CharField(max_length=4000, allow_blank=True, default="")
    # Left out unless they are switched on.
    people = serializers.BooleanField(default=False)
    money = serializers.BooleanField(default=False)
    estimates = serializers.BooleanField(default=False)

    def get_fields(self):
        # `from` is a word of the language, so it cannot be written as the others are.
        return {**super().get_fields(), "from": serializers.DateField(allow_null=True, default=None)}

    def validate(self, attrs):
        known = report_content.SECTIONS[attrs["kind"]]
        attrs["sections"] = [name for name in dict.fromkeys(attrs["sections"]) if name in known]
        if not attrs["sections"]:
            raise serializers.ValidationError({"sections": "required"})
        if attrs["from"] and attrs["to"] and attrs["from"] > attrs["to"]:
            raise serializers.ValidationError({"to": "invalid"})
        return attrs


def _options(request):
    form = ReportOptions(data=request.data)
    form.is_valid(raise_exception=True)
    return form.validated_data


class ProjectReportsView(OneProjectView):
    def get(self, request, project_id):
        return Response(reports.of_project(request.user.id, project_id))

    def post(self, request, project_id):
        report = reports.make(request.user, project_id, _options(request))
        return Response(reports.shown(report, request.user.id), status=202)


class ReportWidgetsView(OneProjectView):
    def get(self, request, project_id):
        return Response({"results": reports.widgets(request.user.id, project_id)})


class ReportPreviewView(OneProjectView):
    """The report as it would be, with fewer rows. Nothing of it is kept."""

    def post(self, request, project_id):
        options = _options(request)
        project = reports.check(request.user, project_id, options)
        response = HttpResponse(
            reports.draw(request.user, project, options, preview=True), content_type="application/pdf"
        )
        response["Cache-Control"] = "no-store"
        return response


class ReportView(PzAPIView):
    access_rule = "custom"

    def get(self, request, report_id):
        return Response(reports.shown(reports.find(request.user.id, report_id), request.user.id))

    def delete(self, request, report_id):
        reports.delete(request.user, report_id)
        return Response(status=204)


class ReportAgainView(PzAPIView):
    access_rule = "custom"

    def post(self, request, report_id):
        return Response(reports.shown(reports.again(request.user, report_id), request.user.id), status=202)


class ReportFileView(PzAPIView):
    """Shown in the browser with `?open=1`, otherwise downloaded."""

    access_rule = "custom"

    def get(self, request, report_id):
        report = reports.find(request.user.id, report_id)
        reports.check_areas(report.options)
        if report.asset is None:
            raise NotFound()
        day = report.created_at.astimezone(dashboard_pdf.person_zone(request.user)).date().isoformat()
        name = f"{report_content.file_name(report.title)} {day}.pdf"
        response = HttpResponse(branding.read_file(report.asset), content_type="application/pdf")
        response["Content-Disposition"] = content_disposition_header(request.query_params.get("open") != "1", name)
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response


class HealthInput(serializers.Serializer):
    status = serializers.ChoiceField(Health.Status.choices, allow_null=True)
    reason = serializers.CharField(max_length=REASON_LENGTH, allow_blank=True, default="")


class ViewInput(serializers.Serializer):
    name = serializers.CharField(max_length=OverviewView._meta.get_field("name").max_length)
    query = serializers.CharField(
        max_length=OverviewView._meta.get_field("query").max_length, allow_blank=True, default=""
    )


class ExportInput(serializers.Serializer):
    projects = serializers.ListField(child=serializers.UUIDField(), max_length=5000)
    format = serializers.ChoiceField(FORMATS, default="xlsx")


class OverviewPageView(PzAPIView):
    """Every project that the caller may open. Money is there only where they may see it."""

    access_rule = "signed_in"

    def get(self, request):
        return Response(overview.overview(request.user.id))


@service_accounts.register_owned("work")
def _own(account_id):
    return OverviewView.objects.filter(user=account_id).exists()


class OverviewViewsView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request):
        form = ViewInput(data=request.data)
        form.is_valid(raise_exception=True)
        return Response(overview.keep_view(request.user, **form.validated_data), status=201)


class OverviewViewView(PzAPIView):
    access_rule = "signed_in"

    def delete(self, request, view_id):
        overview.forget_view(request.user, view_id)
        return Response(status=204)


class OverviewExportView(PzAPIView):
    access_rule = "signed_in"

    def post(self, request):
        form = ExportInput(data=request.data)
        form.is_valid(raise_exception=True)
        given = form.validated_data
        data, content_type, extension = overview.export(request.user, given["projects"], given["format"])
        response = HttpResponse(data, content_type=content_type)
        name = f"{overview.file_name(request.user)} {timezone.localdate().isoformat()}.{extension}"
        response["Content-Disposition"] = content_disposition_header(True, name)
        response["Cache-Control"] = "no-store"
        return response


class ProjectHealthView(OneProjectView):
    def put(self, request, project_id):
        form = HealthInput(data=request.data)
        form.is_valid(raise_exception=True)
        overview.choose(request.user, project_id, **form.validated_data)
        return Response(overview.one(request.user.id, project_id))
