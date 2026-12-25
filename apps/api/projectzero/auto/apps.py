# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.app_config import PzAppConfig


class AutoConfig(PzAppConfig):
    default = True
    name = "projectzero.auto"
    label = "pz_auto"

    def ready(self):
        super().ready()

        from celery.schedules import schedule

        from plane.celery import app

        app.conf.beat_schedule["pz-auto-prune-runs"] = {
            "task": "projectzero.auto.retention.tick",
            "schedule": schedule(run_every=86400),
        }
        app.conf.beat_schedule["pz-auto-dates"] = {
            "task": "projectzero.auto.dates.tick",
            "schedule": schedule(run_every=60),
        }
        app.conf.beat_schedule["pz-auto-flows"] = {
            "task": "projectzero.auto.flow.run.sweep",
            "schedule": schedule(run_every=60),
        }
        app.conf.beat_schedule["pz-auto-timers"] = {
            "task": "projectzero.auto.flow.schedule.tick",
            "schedule": schedule(run_every=60),
        }
