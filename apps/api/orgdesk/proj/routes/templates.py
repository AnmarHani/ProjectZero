# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.proj.tpl.rules import RuleCheckView
from orgdesk.proj.tpl.use import PreviewView
from orgdesk.proj.tpl.views import (
    DuplicateView,
    PublishView,
    RestoreView,
    SharingView,
    TemplatesView,
    TemplateView,
    VersionsView,
)

od_urlpatterns = [
    od_path("templates/", TemplatesView.as_view(), "templates"),
    od_path("templates/rules/check/", RuleCheckView.as_view(), "template-rule-check"),
    od_path("templates/<uuid:template_id>/", TemplateView.as_view(), "template"),
    od_path("templates/<uuid:template_id>/sharing/", SharingView.as_view(), "template-sharing"),
    od_path("templates/<uuid:template_id>/duplicate/", DuplicateView.as_view(), "template-duplicate"),
    od_path("templates/<uuid:template_id>/publish/", PublishView.as_view(), "template-publish"),
    od_path("templates/<uuid:template_id>/versions/", VersionsView.as_view(), "template-versions"),
    od_path("templates/<uuid:template_id>/preview/", PreviewView.as_view(), "template-preview"),
    od_path("templates/<uuid:template_id>/versions/<int:version>/restore/", RestoreView.as_view(), "template-restore"),
]
