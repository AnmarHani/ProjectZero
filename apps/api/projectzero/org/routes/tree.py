# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.org.views.folders import FoldersView, FolderView
from projectzero.org.views.tree import TreeView

pz_urlpatterns = [
    pz_path("tree/", TreeView.as_view(), "tree"),
    pz_path("folders/", FoldersView.as_view(), "shared-folders"),
    pz_path("departments/<uuid:department_id>/folders/", FoldersView.as_view(), "folders"),
    pz_path("folders/<uuid:folder_id>/", FolderView.as_view(), "folder"),
]
