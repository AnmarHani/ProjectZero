# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.org.workspace import the_workspace
from plane.app.serializers import ProjectMemberSerializer, WorkSpaceSerializer
from plane.app.views.workspace.user import UserLastProjectWithWorkspaceEndpoint
from plane.db.models import ProjectMember


class LastVisitedView(PzAPIView, UserLastProjectWithWorkspaceEndpoint):
    """The workspace and the person's projects. Plane also lists the projects they were removed from, and looks for
    the last workspace in a column that is gone. There is only one workspace."""

    access_rule = "self"

    def get(self, request):
        workspace = the_workspace()
        memberships = ProjectMember.objects.filter(
            workspace=workspace, member=request.user, is_active=True, project__deleted_at=None
        ).select_related("workspace", "project", "member")
        return Response(
            {
                "workspace_details": WorkSpaceSerializer(workspace).data,
                "project_details": ProjectMemberSerializer(memberships, many=True).data,
            }
        )
