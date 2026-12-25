# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


"""Plane's project-state contract with shared definitions and the separate Blocked group."""

from collections import defaultdict

from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.errors import Conflict, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.items import status_sets as sets
from projectzero.items.status_models import ProjectStatusSet, StateLink
from projectzero.org import access
from projectzero.org.gate import project
from projectzero.org.gate.decisions import Decision
from plane.app.serializers import StateSerializer
from plane.app.views import StateViewSet
from plane.app.views.workspace.state import WorkspaceStatesEndpoint
from plane.db.models import State


class ProjectStates(PzAPIView, StateViewSet):
    access_rule = "custom"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        project.check(request, Decision("project"), kwargs)

    def handle_exception(self, exc):
        if isinstance(exc, serializers.ValidationError):
            return Response(exc.detail, status=400)
        return super().handle_exception(exc)

    def _states(self):
        return self.get_queryset().select_related("pz_status__status")

    def _one(self, pk):
        state = self._states().filter(pk=pk).first()
        if not state:
            raise NotFound()
        return state

    def list(self, request, slug, project_id):
        states = list(self._states())
        rows = StateSerializer(states, many=True).data
        grouped = defaultdict(list)
        for state, row in zip(states, rows, strict=True):
            row["group"] = sets.group(state)
            grouped[row["group"]].append(row)
        for group in grouped.values():
            for index, row in enumerate(group, 1):
                row["order"] = index / len(group)
        return Response(dict(grouped) if request.GET.get("grouped") == "true" else rows)

    def retrieve(self, request, slug, project_id, pk):
        state = self._one(pk)
        return Response(StateSerializer(state).data | {"group": sets.group(state)})

    def _collection(self):
        user = self.request.user
        held = ProjectStatusSet.objects.select_for_update().filter(project_id=self.project_id).first()
        if not held:
            # Imports that have not yet acquired a set keep Plane's native management rules.
            return None
        collection = sets.lock(held.set_id)
        if not sets.can_change(user.id, collection):
            if not access.can(user.id, PROJECT_MANAGE, {PROJECT: self.project_id}):
                raise Refused()
            raise Conflict(
                "statuses_come_from_a_set",
                {"set": sets.identity(collection), "scope": sets.scope(collection)},
                message_key="status_sets.statuses_come_from_a_set",
            )
        return collection

    def _write(self, request, collection, state=None):
        serializer = StateSerializer(instance=state, data=request.data, partial=state is not None)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)
        data = serializer.validated_data
        status = state.pz_status.status if state else None
        change = {k: data[k] for k in ("group", "color") if k in data}
        if "sequence" in data:
            change["sort_order"] = data["sequence"]
        if "name" in data or "name_ar" in data:
            change["name"] = {
                "en": data.get("name", status.name_en if status else ""),
                "ar": data.get("name_ar", status.name_ar if status else ""),
            }
        if status and status.group == "blocked" and change.get("group") == "started":
            change.pop("group")
        if not state:
            change.setdefault("group", "backlog")
        updated = sets.change(request.user, collection, change, status.id if status else None)
        pk = StateLink.objects.get(state__project_id=self.project_id, status=updated).state_id
        if "description" in data:
            State.objects.filter(pk=pk).update(description=data["description"])
        return self.retrieve(request, self.kwargs["slug"], self.project_id, pk)

    @transaction.atomic
    def create(self, request, slug, project_id):
        collection = self._collection()
        return (
            self._write(request, collection)
            if collection
            else super().create(request, slug=slug, project_id=project_id)
        )

    @transaction.atomic
    def partial_update(self, request, slug, project_id, pk):
        collection = self._collection()
        if not collection:
            return super().partial_update(request, slug=slug, project_id=project_id, pk=pk)
        return self._write(request, collection, self._one(pk))

    @transaction.atomic
    def mark_as_default(self, request, slug, project_id, pk):
        collection = self._collection()
        if not collection:
            return super().mark_as_default(request, slug=slug, project_id=project_id, pk=pk)
        sets.change(request.user, collection, {"default": True}, self._one(pk).pz_status.status_id)
        return Response(status=204)

    @transaction.atomic
    def destroy(self, request, slug, project_id, pk):
        collection = self._collection()
        if not collection:
            return super().destroy(request, slug=slug, project_id=project_id, pk=pk)
        sets.delete_status(request.user, collection, self._one(pk).pz_status.status_id)
        return Response(status=204)


class WorkspaceStates(PzAPIView, WorkspaceStatesEndpoint):
    access_rule = "signed_in"

    def get(self, request, slug):
        response = super().get(request, slug)
        blocked = {
            str(pk)
            for pk in StateLink.objects.filter(
                state_id__in=[row["id"] for row in response.data], status__group="blocked"
            ).values_list("state_id", flat=True)
        }
        if blocked:
            by_group = defaultdict(list)
            for row in response.data:
                if str(row["id"]) in blocked:
                    row["group"] = "blocked"
                by_group[row["group"]].append(row)
            for rows in by_group.values():
                for index, row in enumerate(rows, 1):
                    row["order"] = index / len(rows)
        return response
