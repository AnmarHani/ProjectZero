# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import NotFound
from projectzero.core.views import PzAPIView
from projectzero.req import resolve_rows, rows
from projectzero.req.models import Request, Status
from projectzero.req.views.reading import page_of
from plane.db.models import Issue


class Resolver(serializers.Serializer):
    resolver = serializers.UUIDField(allow_null=True)


class Team(serializers.Serializer):
    team = serializers.UUIDField(allow_null=True)


class Priority(serializers.Serializer):
    priority = serializers.ChoiceField(Issue.PRIORITY_CHOICES)


class NewStatus(serializers.Serializer):
    status = serializers.ChoiceField(Status.Standard.choices)
    # One of the department's own that means the same. Without it the standard one.
    id = serializers.UUIDField(required=False)


class CommandView(PzAPIView):
    """Does one command of `service.lifecycle` and answers with the row of the request as it is now."""

    access_rule = "custom"
    command = None
    body = serializers.Serializer

    def post(self, request, request_id):
        user, found = request.user, Request.objects.visible_to(request.user.id).filter(pk=request_id)
        # Before the body is read: whoever may not open the request is not told what is wrong with the body.
        if not found.exists():
            raise NotFound()
        body = self.body(data=request.data)
        body.is_valid(raise_exception=True)
        self.command(user, request_id, **body.validated_data)
        [row] = rows.rows(found.all(), user.id)
        return Response(row)


class ToResolveView(PzAPIView):
    """What the caller has to resolve or may take."""

    access_rule = "self"

    def get(self, request):
        answer = page_of(resolve_rows.to_resolve(request.user.id), request, resolve_rows.listed)
        resolve_rows.mark(answer.data["results"], request.user.id)
        return answer
