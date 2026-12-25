# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Plane's saved-view addresses with explicit, reader-scoped sharing."""

from contextlib import nullcontext
from functools import cached_property

from django.db import transaction
from django.db.models import Exists, OuterRef, Prefetch, prefetch_related_objects
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.errors import Invalid, NotFound, Refused
from projectzero.core.permissions import ORGANIZATION, ORG_SETTINGS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.items import second_names, view_sharing
from projectzero.items.second_name_models import SecondName
from projectzero.items.view_share_models import ViewShare
from projectzero.org import access, changes
from projectzero.org.gate import project
from projectzero.org.gate.decisions import Decision
from projectzero.org.models import AudienceEntry, Department, Team
from plane.app.serializers import IssueViewSerializer
from plane.app.views import IssueViewViewSet, WorkspaceViewViewSet
from plane.bgtasks.recent_visited_task import recent_visited_task
from plane.db.models import IssueView, ProjectMember, UserFavorite, UserRecentVisit, WorkspaceMember
from plane.utils.order_queryset import VIEW_ORDER_BY_ALLOWLIST, sanitize_order_by


class SavedViewSerializer(second_names.WithSecondName, IssueViewSerializer):
    pass


class SavedViews(PzAPIView):
    access_rule = "custom"
    serializer_class = SavedViewSerializer

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.user_id = request.user.id
        self.view_fields = view_sharing.ViewFields(self.user_id, self.project_id)
        if self.project_id is not None:
            # Readers may save private views. Publishing and changing shared views are checked under the lock below.
            project.check(request, Decision("project", write_exempt=True), kwargs)
            membership = ProjectMember.objects.filter(
                project_id=self.project_id, project__archived_at=None, member_id=self.user_id, is_active=True
            )
        else:
            membership = WorkspaceMember.objects.filter(
                workspace__slug=kwargs["slug"], member_id=self.user_id, is_active=True
            )
        member = membership.values("workspace_id").first()
        if not member:
            raise NotFound()
        self.workspace_id = member["workspace_id"]

    @cached_property
    def manages(self):
        return access.can(self.user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True})

    def _rights(self, view):
        return view_sharing.permissions(
            view,
            self.user_id,
            manages=not view.owned_by.is_active and self.manages,
        )

    def get_queryset(self):
        rows = IssueView.objects.filter(
            view_sharing.visible_to(self.user_id), workspace_id=self.workspace_id, project_id=self.project_id
        ).select_related("owned_by", "pz_share__audience")
        if self.project_id:
            favorites = UserFavorite.objects.filter(
                user_id=self.user_id,
                workspace_id=self.workspace_id,
                project_id=self.project_id,
                entity_identifier=OuterRef("pk"),
                entity_type="view",
            )
            return rows.annotate(is_favorite=Exists(favorites)).order_by("-is_favorite", "name", "pk")
        order = sanitize_order_by(
            self.request.GET.get("order_by", "-created_at"), VIEW_ORDER_BY_ALLOWLIST, "-created_at"
        )
        return rows.order_by(order, "pk")

    def _one(self, pk, *, lock=False):
        rows = self.get_queryset()
        if lock:
            rows = rows.select_for_update(of=("self",))
        view = rows.filter(pk=pk).first()
        if view is None:
            raise NotFound()
        return view

    def _load_audiences(self, rows):
        # Only owners see the audience. Load their labels together in the reader's language.
        locale = i18n.current_locale()
        entries = AudienceEntry.objects.select_related("user").prefetch_related(
            Prefetch("team", Team.objects.labelled(locale)),
            Prefetch("department", Department.objects.labelled(locale)),
        )
        prefetch_related_objects(
            [v for v in rows if v.owned_by_id == self.user_id and hasattr(v, "pz_share")],
            Prefetch("pz_share__audience__entries", entries),
        )

    def _describe(self, view, data):
        data["pz"] = view_sharing.describe(view, self._rights(view))
        if self.view_fields.restrict(data):
            data["pz"]["filters_limited"] = True
        return data

    def _row(self, view):
        self._load_audiences([view])
        return self._describe(view, self.serializer_class(view).data)

    def list(self, request, **kwargs):
        rows = list(self.get_queryset())
        self._load_audiences(rows)
        fields = [field for field in request.GET.get("fields", "").split(",") if field]
        data = self.serializer_class(rows, many=True, fields=fields or None).data
        for view, row in zip(rows, data, strict=True):
            self._describe(view, row)
        return Response(data)

    def retrieve(self, request, slug, pk, **kwargs):
        view = self._one(pk)
        recent_visited_task.delay(
            slug=slug, project_id=self.project_id, entity_name="view", entity_identifier=pk, user_id=self.user_id
        )
        return Response(self._row(view))

    def create(self, request, **kwargs):
        return self._save(request)

    def update(self, request, pk, **kwargs):
        return self._save(request, pk)

    def partial_update(self, request, pk, **kwargs):
        return self._save(request, pk, partial=True)

    @transaction.atomic
    def _save(self, request, pk=None, *, partial=False):
        if not isinstance(request.data, dict):
            raise Invalid()
        # Team membership and deletion use this same lock. Validate and save a selection under it.
        with changes.change(request.user) if "pz" in request.data else nullcontext():
            view = self._one(pk, lock=True) if pk else None
            if view and view.owned_by_id != self.user_id and ("pz" in request.data or "access" in request.data):
                raise Refused()
            choice = view_sharing.selection(request.data, view)
            if view and not self._rights(view)["can_change"]:
                # An owner who lost publishing rights can still withdraw sharing, but cannot bundle other edits.
                if not (
                    view.owned_by_id == self.user_id
                    and not view.is_locked
                    and choice
                    and choice["sharing"] == "private"
                    and request.data.keys() <= {"pz", "access"}
                ):
                    raise Refused()
            if view:
                self.view_fields.check_update(view, request.data)
            values = (
                {}
                if view
                else {"owned_by": request.user, "project_id": self.project_id, "workspace_id": self.workspace_id}
            )
            if choice:
                values["access"] = int(choice["sharing"] == "everyone")
            serializer = self.serializer_class(view, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            view_sharing.protect_controls(view, self.user_id, serializer.validated_data)
            saved = serializer.save(**values)
            shared = choice["sharing"] != "private" if choice else view_sharing.is_shared(saved)
            if shared and not view_sharing.may_publish(saved, self.user_id):
                raise Refused()
            if choice:
                view_sharing.save_choice(saved, choice)
            return Response(self._row(self._one(saved.pk)), status=200 if pk else 201)

    @transaction.atomic
    def destroy(self, request, pk, **kwargs):
        view = self._one(pk, lock=True)
        if not self._rights(view)["can_delete"]:
            raise Refused()
        # Plane soft-deletes the view, so FK cascades alone would keep its team in use.
        ViewShare.objects.filter(view=view).delete()
        SecondName.objects.filter(kind="view", thing_id=pk).delete()
        UserFavorite.objects.filter(workspace_id=self.workspace_id, entity_type="view", entity_identifier=pk).delete()
        UserRecentVisit.objects.filter(workspace_id=self.workspace_id, entity_name="view", entity_identifier=pk).delete(
            soft=False
        )
        view.delete()
        return Response(status=204)


class ProjectSavedViews(SavedViews, IssueViewViewSet):
    pass


class WorkspaceSavedViews(SavedViews, WorkspaceViewViewSet):
    pass
