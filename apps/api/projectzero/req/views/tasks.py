# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.req import actions, detail
from projectzero.req.service import tasks


class Task(serializers.Serializer):
    task = serializers.UUIDField()


class Link(serializers.Serializer):
    link = serializers.UUIDField()


class TaskRequestsView(PzAPIView):
    """The requests that led to a work item. One that the caller may not open says nothing but that it is there."""

    access_rule = "custom"

    def get(self, request, issue_id):
        return Response({"results": tasks.requests_of(request.user.id, issue_id)})


@actions.provider
def _actions(request, user_id, lines):
    return {"link_tasks"} if tasks.may_link(request, user_id) else set()


@detail.register_pz
def _tasks(requests, user_id):
    return {request.pk: {"tasks": tasks.of(request, user_id)} for request in requests}
