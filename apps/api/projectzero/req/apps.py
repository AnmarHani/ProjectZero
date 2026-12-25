# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.app_config import PzAppConfig


class ReqConfig(PzAppConfig):
    default = True
    name = "projectzero.req"
    label = "pz_req"

    def ready(self):
        super().ready()
        from celery.schedules import schedule

        from projectzero.org.access import scoped
        from projectzero.req import scope
        from plane.celery import app

        app.conf.beat_schedule["pz-approval-targets"] = {
            "task": "projectzero.req.jobs.queue_step_targets",
            "schedule": schedule(run_every=15 * 60),
            "options": {"expire_seconds": 15 * 60},
        }
        app.conf.beat_schedule["pz-request-files"] = {
            "task": "projectzero.req.jobs.queue_unused_files",
            "schedule": schedule(run_every=86400),
        }
        scoped.register_source("requests", scope.requests)
