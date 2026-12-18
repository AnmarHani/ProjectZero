# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.proj.tpl.capture import SaveAsView
from orgdesk.proj.tpl.orphans import OrphansView, OwnerView
from orgdesk.proj.tpl.rules import RuleCheckView
from orgdesk.proj.tpl.schedules import RunNowView, SchedulesView, ScheduleView
from orgdesk.proj.tpl.trace import MadeFromView
from orgdesk.proj.tpl.use import PreviewView, RetryView, RunListView, RunsView, RunView, UndoView
from orgdesk.proj.tpl.views import (
    DuplicateView,
    HiddenView,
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
    od_path("templates/from/", SaveAsView.as_view(), "template-from"),
    od_path("templates/orphans/", OrphansView.as_view(), "template-orphans"),
    od_path("templates/<uuid:template_id>/", TemplateView.as_view(), "template"),
    od_path("templates/<uuid:template_id>/sharing/", SharingView.as_view(), "template-sharing"),
    od_path("templates/<uuid:template_id>/duplicate/", DuplicateView.as_view(), "template-duplicate"),
    od_path("templates/<uuid:template_id>/hidden/", HiddenView.as_view(), "template-hidden"),
    od_path("templates/<uuid:template_id>/owner/", OwnerView.as_view(), "template-owner"),
    od_path("templates/<uuid:template_id>/publish/", PublishView.as_view(), "template-publish"),
    od_path("templates/<uuid:template_id>/versions/", VersionsView.as_view(), "template-versions"),
    od_path("templates/<uuid:template_id>/preview/", PreviewView.as_view(), "template-preview"),
    od_path("templates/<uuid:template_id>/versions/<int:version>/restore/", RestoreView.as_view(), "template-restore"),
    od_path("templates/<uuid:template_id>/runs/", RunsView.as_view(), "template-runs"),
    od_path("template-runs/", RunListView.as_view(), "template-run-list"),
    od_path("template-runs/<uuid:run_id>/", RunView.as_view(), "template-run"),
    od_path("template-runs/<uuid:run_id>/undo/", UndoView.as_view(), "template-run-undo"),
    od_path("template-runs/<uuid:run_id>/retry/", RetryView.as_view(), "template-run-retry"),
    od_path("template-schedules/", SchedulesView.as_view(), "template-schedules"),
    od_path("template-schedules/<uuid:schedule_id>/", ScheduleView.as_view(), "template-schedule"),
    od_path("template-schedules/<uuid:schedule_id>/run-now/", RunNowView.as_view(), "template-schedule-run-now"),
    od_path("made-from/read/", MadeFromView.as_view(), "made-from-read"),
]
