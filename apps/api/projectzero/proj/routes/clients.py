# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.proj import clients
from projectzero.proj.client_views import (
    ArchiveView,
    ChoicesView,
    ClientsView,
    ClientView,
    LogoView,
    ProjectClientsView,
)

ONE = "clients/<uuid:client_id>/"
pz_urlpatterns = [
    pz_path("clients/", ClientsView.as_view(), "clients"),
    pz_path("clients/choices/", ChoicesView.as_view(), "client-choices"),
    pz_path(ONE, ClientView.as_view(), "client"),
    pz_path(ONE + "archive/", ArchiveView.as_view(command=clients.archive), "client-archive"),
    pz_path(ONE + "restore/", ArchiveView.as_view(command=clients.restore), "client-restore"),
    pz_path(ONE + "logo/", LogoView.as_view(), "client-logo"),
    pz_path("projects/<uuid:project_id>/clients/", ProjectClientsView.as_view(), "project-clients"),
]
