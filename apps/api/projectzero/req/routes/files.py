# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.files import FilesView, FileView

pz_urlpatterns = [
    pz_path("requests/<uuid:request_id>/files/", FilesView.as_view(), "request-files"),
    pz_path("requests/<uuid:request_id>/files/<uuid:file_id>/", FileView.as_view(), "request-file"),
]
