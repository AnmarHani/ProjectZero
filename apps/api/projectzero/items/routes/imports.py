# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views import imports

IMPORTS = "projects/<uuid:project_id>/imports/"
ONE = IMPORTS + "<uuid:import_id>/"

pz_urlpatterns = [
    pz_path(IMPORTS, imports.ImportsView.as_view(), "imports"),
    pz_path(ONE, imports.ImportView.as_view(), "import"),
    pz_path(ONE + "review/", imports.ReviewView.as_view(), "import-review"),
    pz_path(ONE + "start/", imports.StartView.as_view(), "import-start"),
    pz_path(ONE + "undo/", imports.UndoView.as_view(), "import-undo"),
    pz_path(ONE + "problems/", imports.ProblemsView.as_view(), "import-problems"),
]
