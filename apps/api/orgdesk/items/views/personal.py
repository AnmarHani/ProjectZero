# SPDX-License-Identifier: AGPL-3.0-only

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.views import OdAPIView
from orgdesk.items.personal_models import PersonalTask

FINISHED_SHOWN = 100


class ChecklistEntry(serializers.Serializer):
    text = serializers.CharField(max_length=255)
    done = serializers.BooleanField(default=False)


class PersonalTaskSerializer(serializers.ModelSerializer):
    checklist = serializers.ListField(child=ChecklistEntry(), required=False, max_length=100)
    done = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = PersonalTask
        fields = ("id", "title", "notes", "due_on", "priority", "checklist", "done", "created_at", "done_at")
        read_only_fields = ("created_at", "done_at")
        extra_kwargs = {"notes": {"max_length": 20_000}}

    def validate(self, values):
        if "done" in values:
            values["done_at"] = timezone.now() if values.pop("done") else None
        return values


class PersonalTasksView(OdAPIView):
    """The caller's own tasks. Nothing here is written to the log: an entry would tell others that a task exists."""

    access_rule = "self"

    def get(self, request):
        tasks = PersonalTask.objects.of(request.user.id)
        waiting = tasks.filter(done_at=None).order_by("due_on", "created_at")
        finished = tasks.exclude(done_at=None).order_by("-done_at")[:FINISHED_SHOWN]
        return Response({"results": PersonalTaskSerializer([*waiting, *finished], many=True).data})

    def post(self, request):
        body = PersonalTaskSerializer(PersonalTask(owner=request.user), data=request.data)
        body.is_valid(raise_exception=True)
        body.save()
        return Response(body.data, status=201)


class PersonalTaskView(OdAPIView):
    access_rule = "self"

    def patch(self, request, task_id):
        body = PersonalTaskSerializer(self._task(request, task_id), data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        body.save()
        return Response(body.data)

    def delete(self, request, task_id):
        self._task(request, task_id).delete()
        return Response(status=204)

    def _task(self, request, task_id):
        return get_object_or_404(PersonalTask.objects.of(request.user.id), id=task_id)
