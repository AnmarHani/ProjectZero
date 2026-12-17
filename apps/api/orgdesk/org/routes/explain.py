# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.org.views.explain import ExplainView

od_urlpatterns = [od_path("access/explain/", ExplainView.as_view(), "access-explain")]
