# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.jobs_views import BackupsView, FailedJobsView, JobRetryView, JobsSummaryView
from projectzero.core.routing import pz_path

pz_urlpatterns = [
    pz_path("jobs/failed/", FailedJobsView.as_view(), "jobs-failed"),
    pz_path("jobs/failed/<uuid:job_id>/retry/", JobRetryView.as_view(), "job-retry", returns_data=False),
    pz_path("jobs/summary/", JobsSummaryView.as_view(), "jobs-summary"),
    pz_path("backups/", BackupsView.as_view(), "backups"),
]
