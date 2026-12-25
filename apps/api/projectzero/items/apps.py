# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.app_config import PzAppConfig


class ItemsConfig(PzAppConfig):
    default = True
    name = "projectzero.items"
    label = "pz_items"

    def ready(self):
        super().ready()

        from celery.schedules import schedule

        from projectzero.core import hooks
        from projectzero.items import formulas  # noqa: F401
        from projectzero.items.query.backend import PzFilterBackend
        from plane.celery import app

        # Called once for each list, so each request has a backend of its own.
        hooks.register("filter_backend", PzFilterBackend)

        # The upkeep of meetings: one job every 15 minutes. A tick that could not start in time is
        # dropped, because the next one does the same work.
        app.conf.beat_schedule |= {
            "pz-personal-calendly": {
                "task": "projectzero.items.meeting_tasks.personal_calendly",
                "schedule": schedule(run_every=15),
                "options": {"expire_seconds": 15},
            },
            "pz-meetings-tick": {
                "task": "projectzero.items.meeting_tasks.tick",
                "schedule": schedule(run_every=15 * 60),
                "options": {"expire_seconds": 15 * 60},
            },
        }
