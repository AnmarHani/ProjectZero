# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.req.views.comments import CommentsView

od_urlpatterns = [od_path("requests/<uuid:request_id>/comments/", CommentsView.as_view(), "request-comments")]
