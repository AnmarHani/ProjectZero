# SPDX-License-Identifier: AGPL-3.0-only

"""What Plane allows a workspace admin, of whom there are none. Here it takes the permission to change the
organization's settings.

Every other place where Plane asks for one is listed in `docs/research/workspace-admin-endpoints.md`.
"""

from inspect import unwrap

from django.db import transaction
from rest_framework.response import Response

from orgdesk.core import audit, org_settings
from orgdesk.core.errors import NotFound, Refused
from orgdesk.core.permissions import ORG_SETTINGS_MANAGE, ORGANIZATION
from orgdesk.core.views import OdAPIView
from orgdesk.org import access
from plane.app.permissions import WorkspaceEntityPermission
from plane.app.serializers import WorkSpaceSerializer
from plane.app.views import WorkspaceFileAssetEndpoint, WorkSpaceViewSet, WorkspaceViewViewSet
from plane.bgtasks.storage_metadata_task import get_asset_object_metadata
from plane.db.models import FileAsset, UserFavorite

LOGO = FileAsset.EntityTypeContext.WORKSPACE_LOGO

audit.register_action("workspace.settings_changed", "workspace", keys=("settings",))


def _require_permission(request):
    if not access.can(request.user.id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True}):
        raise Refused()


def _record(request, workspace_id, changed):
    if changed:
        after = {"settings": sorted(changed)}
        audit.record("workspace.settings_changed", actor=request.user, target_id=workspace_id, after=after)


class _WorkspaceSerializer(WorkSpaceSerializer):
    class Meta(WorkSpaceSerializer.Meta):
        # Every link holds the slug. A logo is a file that was uploaded here, not the address of a picture elsewhere.
        read_only_fields = [*WorkSpaceSerializer.Meta.read_only_fields, "slug", "logo", "logo_asset"]


class WorkspaceView(OdAPIView, WorkSpaceViewSet):
    access_rule = "signed_in"
    write_rule = ORG_SETTINGS_MANAGE
    # Lets in everyone who works here. Plane's own class wants a workspace admin for a change.
    permission_classes = [WorkspaceEntityPermission]
    serializer_class = _WorkspaceSerializer

    def partial_update(self, request, *args, **kwargs):
        return unwrap(WorkSpaceViewSet.partial_update)(self, request, *args, **kwargs)

    @transaction.atomic
    def perform_update(self, serializer):
        workspace, values = serializer.instance, serializer.validated_data
        changed = {key for key, value in values.items() if getattr(workspace, key) != value}
        serializer.save()
        if "timezone" in changed:
            org_settings.update(self.request.user, {"timezone": values["timezone"]})  # the two are always equal
        _record(self.request, workspace.id, changed - {"timezone"})


class WorkspaceSavedView(OdAPIView, WorkspaceViewViewSet):
    """Views over all projects. Their owners change them, and whoever has the permission changes those of others."""

    access_rule = "custom"

    def partial_update(self, request, slug, pk):
        view = self._to_change(request, pk)
        if view.owned_by_id == request.user.id:
            return super().partial_update(request, slug=slug, pk=pk)
        serializer = self.get_serializer(view, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def destroy(self, request, slug, pk):
        self._to_change(request, pk).delete()
        UserFavorite.objects.filter(
            workspace__slug=slug, entity_identifier=pk, project__isnull=True, entity_type="view"
        ).delete()
        return Response(status=204)

    def _to_change(self, request, pk):
        view = self.get_queryset().filter(pk=pk).first()  # without the private views of other people
        if not view:
            raise NotFound()
        if view.owned_by_id != request.user.id:
            _require_permission(request)
        return view


class WorkspaceFileView(OdAPIView, WorkspaceFileAssetEndpoint):
    """Changes only what happens to the workspace's logo. Every other file is left to Plane."""

    access_rule = "custom"

    def post(self, request, slug):
        if request.data.get("entity_type") != LOGO:
            return super().post(request, slug=slug)
        _require_permission(request)
        # Plane takes a logo from nobody. So it is uploaded as a picture that belongs to nothing yet.
        request.data["entity_type"] = FileAsset.EntityTypeContext.DRAFT_ISSUE_DESCRIPTION
        response = super().post(request, slug=slug)
        if response.status_code == 200:
            logo = FileAsset.objects.get(id=response.data["asset_id"])
            logo.entity_type = LOGO
            logo.save(update_fields=["entity_type"])
            response.data["asset_url"] = logo.asset_url  # depends on what the file is for
        return response

    def patch(self, request, slug, asset_id):
        """The browser calls this when the file has arrived."""
        logo = self._logo(request, slug, asset_id)
        if not logo:
            return super().patch(request, slug=slug, asset_id=asset_id)
        with transaction.atomic():
            logo.is_uploaded = True
            logo.save(update_fields=["is_uploaded"])
            self.entity_asset_save(logo.id, LOGO, logo, request)
            _record(request, logo.workspace_id, {"logo"})
        get_asset_object_metadata.delay(asset_id=str(logo.id))
        return Response(status=204)

    def delete(self, request, slug, asset_id):
        logo = self._logo(request, slug, asset_id)
        if not logo:
            return super().delete(request, slug=slug, asset_id=asset_id)
        with transaction.atomic():
            self.asset_delete(logo.id)
            self.entity_asset_delete(LOGO, logo, request)
            _record(request, logo.workspace_id, {"logo"})
        return Response(status=204)

    def _logo(self, request, slug, asset_id):
        logo = FileAsset.objects.filter(id=asset_id, workspace__slug=slug, entity_type=LOGO).first()
        if logo:
            _require_permission(request)
        return logo
