# SPDX-License-Identifier: AGPL-3.0-only

import re

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import serializers

from projectzero.core import audit
from projectzero.core.errors import Invalid
from projectzero.core.views import PzAPIView
from projectzero.items import exports
from projectzero.org.workspace import the_workspace
from plane.db.models import ExporterHistory

# How the history tells the export of a list from one of whole projects, which has no name.
LIST = "list"
NOT_IN_A_FILE_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


class Body(serializers.Serializer):
    project = serializers.UUIDField(required=False, allow_null=True)
    cycle = serializers.UUIDField(required=False, allow_null=True)
    module = serializers.UUIDField(required=False, allow_null=True)
    view = serializers.UUIDField(required=False, allow_null=True)
    params = serializers.DictField(required=False, default=dict)
    columns = serializers.ListField(child=serializers.CharField(max_length=100), required=False, max_length=200)
    format = serializers.ChoiceField(choices=exports.FORMATS)


class ExportWorkItemsView(PzAPIView):
    """What a list or view shows, as a file. Who cannot open the project gets the project's 404."""

    access_rule = "signed_in"

    def post(self, request):
        body = Body(data=request.data)
        body.is_valid(raise_exception=True)
        given = body.validated_data
        if (given.get("cycle") or given.get("module")) and not given.get("project"):
            raise Invalid()
        export = exports.build(request.user, given)
        content, content_type, extension = exports.write(export, given["format"])
        with transaction.atomic():
            # In the person's own history, beside the exports of whole projects. The file itself is not kept.
            ExporterHistory.objects.create(
                workspace=the_workspace(),
                name=LIST,
                project=[given["project"]] if given.get("project") else [],
                provider=given["format"],
                status="completed",
                initiated_by=request.user,
            )
            audit.record(
                "export.requested",
                actor=request.user,
                project_id=given.get("project"),
                after={
                    "format": given["format"],
                    "projects": [str(given["project"])] if given.get("project") else [],
                    "rows": export.count,
                },
            )
        name = NOT_IN_A_FILE_NAME.sub(" ", export.name).strip() or "export"
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = content_disposition_header(
            True, f"{name} {timezone.localdate(timezone=exports.org_zone()).isoformat()}.{extension}"
        )
        response["Cache-Control"] = "no-store"
        return response
