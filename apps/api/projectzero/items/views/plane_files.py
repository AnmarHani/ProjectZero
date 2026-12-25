# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.views import PzAPIView
from projectzero.items import field_files
from projectzero.org.gate import project
from projectzero.org.gate.decisions import Decision
from plane.app.views.issue.attachment import IssueAttachmentV2Endpoint


class ItemFilesView(PzAPIView, IssueAttachmentV2Endpoint):
    """Plane's list of an item's attachments, without the files of fields that the caller may not see. Uploading is
    Plane's."""

    access_rule = "custom"
    # Changing and deleting are at the address of one file. No page of Plane uses them here.
    http_method_names = ["get", "post", "head", "options"]

    def initial(self, request, *args, **kwargs):
        # As the gate would, because our addresses pass it without the check of a project.
        project.check(request, Decision("project"), kwargs)
        super().initial(request, *args, **kwargs)

    def get(self, request, slug, project_id, issue_id):
        response = super().get(request, slug=slug, project_id=project_id, issue_id=issue_id)
        if response.status_code == 200:
            hidden = field_files.hidden_files(request.user.id, issues=[issue_id])
            response.data = [file for file in response.data if str(file["id"]) not in hidden]
        return response
