# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.req.views.tasks import TaskRequestsView

pz_urlpatterns = [pz_path("items/<uuid:issue_id>/requests/", TaskRequestsView.as_view(), "item-requests")]
