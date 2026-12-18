# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class ProjConfig(OdAppConfig):
    default = True
    name = "orgdesk.proj"
    label = "od_proj"

    def ready(self):
        super().ready()

        from celery.schedules import schedule

        from plane.celery import app

        # Recurring work (design 11.14): one job every 15 minutes. A tick that could not start in time is dropped,
        # because the next one does the same work.
        app.conf.beat_schedule |= {
            "od-templates-schedules": {
                "task": "orgdesk.proj.tpl.schedule_tasks.tick",
                "schedule": schedule(run_every=15 * 60),
                "options": {"expire_seconds": 15 * 60},
            },
            # Timers left running for 12 hours are stopped (FR-25), at most 15 minutes late.
            "od-time-tick": {
                "task": "orgdesk.proj.time_tasks.tick",
                "schedule": schedule(run_every=15 * 60),
                "options": {"expire_seconds": 15 * 60},
            },
        }
