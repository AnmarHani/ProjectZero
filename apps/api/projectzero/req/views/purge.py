# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import Invalid
from projectzero.core.permissions import ORG_ACCESS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org.views.grants import Reason
from projectzero.req.service import purge


class AskToDeleteView(PzAPIView):
    access_rule = ORG_ACCESS_MANAGE

    def post(self, request, ref):
        body = Reason(data=request.data)
        body.is_valid(raise_exception=True)
        reason = body.validated_data.get("reason")
        if not reason:  # before the request is looked up, so that nobody tries numbers without leaving a trace
            raise Invalid("reason_required")
        purge.ask(request.user, ref, reason)
        return Response(status=204)


class DeletionView(PzAPIView):
    """The answer of a manager of the department."""

    access_rule = "custom"

    def post(self, request, request_id):
        purge.agree(request.user, request_id)
        return Response(status=204)

    def delete(self, request, request_id):
        purge.keep(request.user, request_id)
        return Response(status=204)


class Before(serializers.Serializer):
    before = serializers.DateField()


class PurgeView(PzAPIView):
    """The ended requests of a department, for its managers and the org admins. `before` counts those that ended
    before that day."""

    access_rule = "custom"

    def get(self, request, department_id):
        before = None
        if "before" in request.query_params:
            body = Before(data=request.query_params)
            body.is_valid(raise_exception=True)
            before = body.validated_data["before"]
        return Response(purge.purge_state(request.user, department_id, before))

    def post(self, request, department_id):
        body = Before(data=request.data)
        body.is_valid(raise_exception=True)
        purge.ask_purge(request.user, department_id, body.validated_data["before"])
        return Response(purge.purge_state(request.user, department_id))

    def delete(self, request, department_id):
        purge.keep_purge(request.user, department_id)
        return Response(status=204)


class PurgeAgreementView(PzAPIView):
    """Another manager or an org admin agrees, and a job deletes them."""

    access_rule = "custom"

    def post(self, request, department_id):
        purge.agree_purge(request.user, department_id)
        return Response(status=204)
