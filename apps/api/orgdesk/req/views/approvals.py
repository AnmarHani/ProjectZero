# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.views import OdAPIView
from orgdesk.req import approval_rows, rows
from orgdesk.req.models import Decision, Request
from orgdesk.req.service import decide
from orgdesk.req.views.reading import page_of
from orgdesk.req.views.requests import SubmitView


class Which(serializers.Serializer):
    decided = serializers.BooleanField(default=False)


class Answer(serializers.Serializer):
    decision = serializers.ChoiceField(Decision.Kind.choices)
    comment = serializers.CharField(max_length=10_000, allow_blank=True, default="")


class MyApprovalsView(OdAPIView):
    """What waits for the caller's decision, or with `decided=1` what they decided."""

    access_rule = "custom"

    def get(self, request):
        which = Which(data=request.query_params)
        which.is_valid(raise_exception=True)
        if which.validated_data["decided"]:
            return page_of(approval_rows.decided(request.user.id), request, approval_rows.of_decided)
        return page_of(approval_rows.waiting(request.user.id), request, approval_rows.of_waiting)


class DecideView(OdAPIView):
    access_rule = "custom"

    def post(self, request, assignment_id):
        body = Answer(data=request.data)
        body.is_valid(raise_exception=True)
        user = request.user
        made = decide.decide(user, assignment_id, **body.validated_data)
        [row] = rows.rows(Request.objects.visible_to(user.id).filter(pk=made.request_id), user.id)
        following = approval_rows.waiting(user.id).first()
        return Response(
            {
                "request": row,
                "recorded": {"decision": made.decision, "at": made.decided_at},
                "next_assignment_id": following and following.id,
            }
        )


class ResubmitView(SubmitView):
    command = staticmethod(decide.resubmit)
