# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.jobs_views import BackupsView, FailedJobsView, JobRetryView, JobsSummaryView
from orgdesk.core.routing import od_path

od_urlpatterns = [
    od_path("jobs/failed/", FailedJobsView.as_view(), "jobs-failed"),
    od_path("jobs/failed/<uuid:job_id>/retry/", JobRetryView.as_view(), "job-retry", returns_data=False),
    od_path("jobs/summary/", JobsSummaryView.as_view(), "jobs-summary"),
    od_path("backups/", BackupsView.as_view(), "backups"),
]
