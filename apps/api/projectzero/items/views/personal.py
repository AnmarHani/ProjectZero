# SPDX-License-Identifier: AGPL-3.0-only

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT_ITEMS_WRITE, PROJECT_READ
from projectzero.core.views import PzAPIView
from projectzero.items import personal, repeat
from projectzero.items.personal_models import PersonalTask
from projectzero.org import access
from plane.db.models import Project

FINISHED_SHOWN = 100


class ChecklistEntry(serializers.Serializer):
    text = serializers.CharField(max_length=255)
    done = serializers.BooleanField(default=False)


class Repeat(serializers.Serializer):
    unit = serializers.ChoiceField(repeat.UNITS)
    every = serializers.IntegerField(min_value=1, max_value=99, default=1)
    days = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=6), required=False)


class PersonalTaskSerializer(serializers.ModelSerializer):
    checklist = serializers.ListField(child=ChecklistEntry(), required=False, max_length=100)
    repeat = Repeat(required=False, allow_null=True)
    done = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = PersonalTask
        fields = (
            *("id", "title", "notes", "due_on", "priority", "checklist", "remind_at", "repeat"),
            *("done", "created_at", "done_at"),
        )
        read_only_fields = ("created_at", "done_at")
        extra_kwargs = {"notes": {"max_length": 20_000}}

    def validate(self, values):
        if "done" in values:
            values["done_at"] = timezone.now() if values.pop("done") else None
        return values


class PersonalTasksView(PzAPIView):
    """The caller's own tasks."""

    access_rule = "self"

    def get(self, request):
        tasks = PersonalTask.objects.of(request.user.id)
        waiting = tasks.filter(done_at=None).order_by("due_on", "created_at")
        finished = tasks.exclude(done_at=None).order_by("-done_at")[:FINISHED_SHOWN]
        return Response({"results": PersonalTaskSerializer([*waiting, *finished], many=True).data})

    def post(self, request):
        return Response(_save(PersonalTask(owner=request.user), request.data), status=201)


def _task(request, task_id):
    """Locked, so that two ticks at once do not make two next tasks."""
    return get_object_or_404(PersonalTask.objects.of(request.user.id).select_for_update(), id=task_id)


class PersonalTaskView(PzAPIView):
    access_rule = "self"

    def patch(self, request, task_id):
        with transaction.atomic():
            return Response(_save(_task(request, task_id), request.data, partial=True))

    def delete(self, request, task_id):
        with transaction.atomic():
            _task(request, task_id).delete()
        return Response(status=204)


class Move(serializers.Serializer):
    project_id = serializers.UUIDField()


class MovePersonalTaskView(PzAPIView):
    """Into a project, where its members see it."""

    access_rule = "self"

    @transaction.atomic
    def post(self, request, task_id):
        body = Move(data=request.data)
        body.is_valid(raise_exception=True)
        task, place = _task(request, task_id), {"project": body.validated_data["project_id"]}
        project = Project.objects.filter(id=place["project"], archived_at=None).first()
        if not project or not access.can(request.user.id, PROJECT_READ, place):
            raise NotFound()
        if not access.can(request.user.id, PROJECT_ITEMS_WRITE, place):
            raise Refused("read_only_role")
        if task.done_at:
            raise Invalid("task_is_done", message_key="personal.done_stays")
        item = personal.move(task, project)
        return Response({"id": item.id, "project_id": project.id, "sequence_id": item.sequence_id}, status=201)


def _save(task, data, partial=False):
    body = PersonalTaskSerializer(task, data=data, partial=partial)
    body.is_valid(raise_exception=True)
    personal.save(task, body.validated_data)
    return PersonalTaskSerializer(task).data
