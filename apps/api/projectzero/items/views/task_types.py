# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Project task types inside Work items."""

from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.items import fields
from projectzero.items.field_models import ItemType
from projectzero.items.meeting_models import Meeting
from projectzero.org import access
from projectzero.org.models import ProjectPlace
from plane.db.models import Issue, IssueType


def _project(user, project_id, *, managing=False):
    projects, _ = access.readable(user.id)
    if managing:
        # Serialize creates and renames even when the project has no types to lock yet.
        projects = projects.select_for_update(no_key=True)
    project = projects.filter(id=project_id, archived_at=None).first()
    if not project:
        raise NotFound()
    if managing and not access.can(user.id, PROJECT_MANAGE, {PROJECT: project.id}):
        raise Refused()
    return project


def _types(project):
    return ItemType.objects.filter(
        project=project,
        category=ItemType.Category.TASK,
        issue_type__workspace_id=project.workspace_id,
        issue_type__deleted_at=None,
    ).select_related("issue_type")


def _shape(row):
    return {
        "id": row.issue_type_id,
        "name_en": row.name_en,
        "name_ar": row.name_ar,
        "is_milestone": row.is_milestone,
        "color": fields.color_of(row),
        "is_active": row.issue_type.is_active,
    }


class Definition(serializers.Serializer):
    name_en = serializers.CharField(max_length=255, allow_blank=True)
    name_ar = serializers.CharField(max_length=255, allow_blank=True)
    is_milestone = serializers.BooleanField()
    color = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)

    def validate_color(self, color):
        if not fields.TYPE_COLOR.fullmatch(color):
            raise serializers.ValidationError()
        return color


class Order(serializers.Serializer):
    order = serializers.ListField(child=serializers.UUIDField())


@transaction.atomic
def _save(request, project_id, task_type_id=None):
    project = _project(request.user, project_id, managing=True)
    rows = _types(project)
    row = None
    if task_type_id:
        row = rows.filter(issue_type_id=task_type_id).first()
        if not row:
            raise NotFound()
    data = request.data
    if (
        not isinstance(data, dict)
        or not all(isinstance(data.get(key), str) for key in ("name_en", "name_ar"))
        or not isinstance(data.get("is_milestone"), bool)
    ):
        raise Invalid()
    body = Definition(data=data)
    body.is_valid(raise_exception=True)
    values = body.validated_data
    color, active = values.pop("color", None), values.pop("is_active", None)
    names = {values[key].casefold() for key in ("name_en", "name_ar") if values[key]}
    if not names:
        raise Invalid()

    # Either label may be shown in either language when the other is blank.
    taken = {"task", "مهمة", *(i18n.t("meetings.type", locale).casefold() for locale in i18n.LOCALES)}
    others = rows.exclude(issue_type_id=task_type_id).values_list("name_en", "name_ar")
    if names & taken or any(name.strip().casefold() in names for pair in others for name in pair):
        raise Conflict("name_taken", message_key="errors.task_type_name_taken")

    label = values["name_en"] or values["name_ar"]
    if row is None:
        last = rows.aggregate(last=Max("issue_type__level"))["last"]
        kind = IssueType(workspace_id=project.workspace_id, level=0 if last is None else last + 1)
    else:
        kind = row.issue_type
    kind.name = label
    if color is not None:
        kind.logo_props = fields.type_logo(color)
    if active is not None:
        kind.is_active = active
    kind.save()
    if row is None:
        row = ItemType.objects.create(project=project, category=ItemType.Category.TASK, issue_type=kind, **values)
    else:
        row.name_en, row.name_ar = values["name_en"], values["name_ar"]
        row.is_milestone = values["is_milestone"]
        row.save()
    return _shape(row)


def _list(user, project):
    return {
        "results": [_shape(row) for row in _types(project).order_by("issue_type__level", "created_at", "id")],
        "can_manage": access.can(user.id, PROJECT_MANAGE, {PROJECT: project.id}),
    }


class TaskTypesView(PzAPIView):
    access_rule = "custom"

    def get(self, request, project_id):
        project = _project(request.user, project_id)
        if request.query_params.get("template") == "1":
            department = ProjectPlace.objects.filter(project=project).values_list("department_id", flat=True).first()
            return Response(
                {
                    "results": [
                        _shape(row)
                        | {
                            "key": row.key,
                            "scope": "builtin" if row.key else "department" if row.department_id else "project",
                        }
                        for row in fields.template_types(project, department)
                    ]
                }
            )
        return Response(_list(request.user, project))

    def post(self, request, project_id):
        return Response(_save(request, project_id), status=201)

    @transaction.atomic
    def put(self, request, project_id):
        """The order in which the types are offered."""
        project = _project(request.user, project_id, managing=True)
        body = Order(data=request.data)
        body.is_valid(raise_exception=True)
        kinds = {row.issue_type_id: row.issue_type for row in _types(project)}
        order = body.validated_data["order"]
        if len(order) != len(kinds) or set(order) != set(kinds):
            raise Conflict("order_changed", message_key="errors.task_type_order_changed")
        for level, kind_id in enumerate(order):
            kinds[kind_id].level = level
        IssueType.objects.bulk_update(kinds.values(), ["level"])
        return Response(_list(request.user, project))


class TaskTypeView(PzAPIView):
    access_rule = "custom"

    def put(self, request, project_id, task_type_id):
        return Response(_save(request, project_id, task_type_id))


class Assignment(serializers.Serializer):
    type_id = serializers.UUIDField(allow_null=True)


class ItemTaskTypeView(PzAPIView):
    access_rule = "custom"

    def get(self, request, project_id, issue_id):
        return self._item(request, project_id, issue_id, writing=False)

    @transaction.atomic
    def put(self, request, project_id, issue_id):
        return self._item(request, project_id, issue_id, writing=True)

    def _item(self, request, project_id, issue_id, *, writing):
        project = _project(request.user, project_id)
        items = Issue.issue_objects.filter(id=issue_id, project=project)
        if writing:
            items = items.select_for_update(of=("self",))
        item = items.first()
        if not item:
            raise NotFound()
        types = _types(project)
        # Meetings can have a separate record even if their Plane type was cleared.
        applicable = (item.type_id is None or types.filter(issue_type_id=item.type_id).exists()) and not (
            Meeting.objects.filter(issue=item).exists()
        )
        can_edit = applicable and access.can(request.user.id, PROJECT_ITEMS_WRITE, {PROJECT: project.id})
        if writing:
            if not can_edit:
                raise Refused()
            body = Assignment(data=request.data)
            body.is_valid(raise_exception=True)
            wanted = body.validated_data["type_id"]
            # An item keeps a type that was switched off later, but no item gets one.
            if (
                wanted
                and wanted != item.type_id
                and not types.filter(issue_type_id=wanted, issue_type__is_active=True).exists()
            ):
                raise NotFound()
            if item.type_id != wanted:
                Issue.objects.filter(id=item.id).update(
                    type_id=wanted, updated_by=request.user, updated_at=timezone.now()
                )
                item.type_id = wanted
        return Response(
            {"type_id": item.type_id if applicable else None, "can_edit": can_edit, "applicable": applicable}
        )
