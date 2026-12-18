# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.proj.tpl.views import DuplicateView, SharingView, TemplatesView, TemplateView

od_urlpatterns = [
    od_path("templates/", TemplatesView.as_view(), "templates"),
    od_path("templates/<uuid:template_id>/", TemplateView.as_view(), "template"),
    od_path("templates/<uuid:template_id>/sharing/", SharingView.as_view(), "template-sharing"),
    od_path("templates/<uuid:template_id>/duplicate/", DuplicateView.as_view(), "template-duplicate"),
]
