# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.app_config import PzAppConfig


class ProjConfig(PzAppConfig):
    default = True
    name = "projectzero.proj"
    label = "pz_proj"

    def ready(self):
        super().ready()

        from celery.schedules import schedule

        from plane.celery import app

        # Recurring work: one job every 15 minutes. A tick that could not start in time is dropped,
        # because the next one does the same work.
        app.conf.beat_schedule |= {
            "pz-templates-schedules": {
                "task": "projectzero.proj.tpl.schedule_tasks.tick",
                "schedule": schedule(run_every=15 * 60),
                "options": {"expire_seconds": 15 * 60},
            },
            # Timers left running for 12 hours are stopped, at most 15 minutes late.
            "pz-time-tick": {
                "task": "projectzero.proj.time_tasks.tick",
                "schedule": schedule(run_every=15 * 60),
                "options": {"expire_seconds": 15 * 60},
            },
        }
