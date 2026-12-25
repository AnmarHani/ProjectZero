# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.core.views_worktabs import WorkTabsView

pz_urlpatterns = [pz_path("me/work-tabs/", WorkTabsView.as_view(), "work-tabs")]
