# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from django.db import transaction
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from projectzero.core.errors import Conflict, NotFound
from projectzero.core.views import PzAPIView
from projectzero.items import labels
from projectzero.items.label_models import LabelLink
from projectzero.org import changes
from projectzero.org.gate import project
from projectzero.org.gate.decisions import Decision
from plane.app.views.issue.label import LabelViewSet


class ProjectLabels(PzAPIView, LabelViewSet):
    """Keep the project controls and Plane's validation for local labels only."""

    access_rule = "custom"
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        project.check(request, Decision("project"), kwargs)

    def handle_exception(self, exc):
        if isinstance(exc, serializers.ValidationError):
            return Response(exc.detail, status=400)
        return super().handle_exception(exc)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        origins = labels.origins([row["id"] for row in response.data])
        for row in response.data:
            row["from"] = origins.get(str(row["id"]))
        response.data.sort(key=lambda row: row["from"] is None)
        return response

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        changes.wait_for_others()
        answer = super().create(request, *args, **kwargs)
        if answer.status_code == 201:
            answer.data["from"] = None
        return answer

    def _local(self, pk):
        changes.wait_for_others()
        if not self.get_queryset().filter(pk=pk).exists():
            raise NotFound()
        if LabelLink.objects.filter(label_id=pk).exists():
            raise Conflict("label_comes_from_above", message_key="labels.label_comes_from_above")

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        self._local(kwargs["pk"])
        answer = super().partial_update(request, *args, **kwargs)
        if answer.status_code == 200:
            answer.data["from"] = None
        return answer

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        self._local(kwargs["pk"])
        return super().destroy(request, *args, **kwargs)
