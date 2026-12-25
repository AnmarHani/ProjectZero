# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.proj.tpl.capture import SaveAsView
from projectzero.proj.tpl.orphans import OrphansView, OwnerView
from projectzero.proj.tpl.rules import RuleCheckView
from projectzero.proj.tpl.schedules import RunNowView, SchedulePreviewView, SchedulesView, ScheduleView
from projectzero.proj.tpl.trace import MadeFromView
from projectzero.proj.tpl.use import PreviewView, RetryView, RunListView, RunsView, RunView, UndoView
from projectzero.proj.tpl.views import (
    DuplicateView,
    HiddenView,
    PublishView,
    RestoreView,
    SharingView,
    TemplatesView,
    TemplateView,
    VersionsView,
)

pz_urlpatterns = [
    pz_path("templates/", TemplatesView.as_view(), "templates"),
    pz_path("templates/rules/check/", RuleCheckView.as_view(), "template-rule-check"),
    pz_path("templates/from/", SaveAsView.as_view(), "template-from"),
    pz_path("templates/orphans/", OrphansView.as_view(), "template-orphans"),
    pz_path("templates/<uuid:template_id>/", TemplateView.as_view(), "template"),
    pz_path("templates/<uuid:template_id>/sharing/", SharingView.as_view(), "template-sharing"),
    pz_path("templates/<uuid:template_id>/duplicate/", DuplicateView.as_view(), "template-duplicate"),
    pz_path("templates/<uuid:template_id>/hidden/", HiddenView.as_view(), "template-hidden"),
    pz_path("templates/<uuid:template_id>/owner/", OwnerView.as_view(), "template-owner"),
    pz_path("templates/<uuid:template_id>/publish/", PublishView.as_view(), "template-publish"),
    pz_path("templates/<uuid:template_id>/versions/", VersionsView.as_view(), "template-versions"),
    pz_path("templates/<uuid:template_id>/preview/", PreviewView.as_view(), "template-preview"),
    pz_path("templates/<uuid:template_id>/versions/<int:version>/restore/", RestoreView.as_view(), "template-restore"),
    pz_path("templates/<uuid:template_id>/runs/", RunsView.as_view(), "template-runs"),
    pz_path("template-runs/", RunListView.as_view(), "template-run-list"),
    pz_path("template-runs/<uuid:run_id>/", RunView.as_view(), "template-run"),
    pz_path("template-runs/<uuid:run_id>/undo/", UndoView.as_view(), "template-run-undo"),
    pz_path("template-runs/<uuid:run_id>/retry/", RetryView.as_view(), "template-run-retry"),
    pz_path("template-schedules/", SchedulesView.as_view(), "template-schedules"),
    pz_path("template-schedules/preview/", SchedulePreviewView.as_view(), "template-schedule-preview"),
    pz_path("template-schedules/<uuid:schedule_id>/", ScheduleView.as_view(), "template-schedule"),
    pz_path("template-schedules/<uuid:schedule_id>/run-now/", RunNowView.as_view(), "template-schedule-run-now"),
    pz_path("made-from/read/", MadeFromView.as_view(), "made-from-read"),
]
