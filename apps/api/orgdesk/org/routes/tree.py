# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.folders import FoldersView, FolderView
from orgdesk.org.views.tree import TreeView

od_urlpatterns = [
    od_path("tree/", TreeView.as_view(), "tree"),
    od_path("departments/<uuid:department_id>/folders/", FoldersView.as_view(), "folders"),
    od_path("folders/<uuid:folder_id>/", FolderView.as_view(), "folder"),
]
