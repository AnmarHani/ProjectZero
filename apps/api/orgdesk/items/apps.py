# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class ItemsConfig(OdAppConfig):
    default = True
    name = "orgdesk.items"
    label = "od_items"

    def ready(self):
        super().ready()

        from celery.schedules import schedule

        from orgdesk.core import hooks
        from orgdesk.items import formulas  # noqa: F401
        from orgdesk.items.query.backend import OdFilterBackend
        from plane.celery import app

        # Called once for each list, so each request has a backend of its own.
        hooks.register("filter_backend", OdFilterBackend)

        # The upkeep of meetings (design 11.12): one job every 15 minutes. A tick that could not start in time is
        # dropped, because the next one does the same work.
        app.conf.beat_schedule |= {
            "od-meetings-tick": {
                "task": "orgdesk.items.meeting_tasks.tick",
                "schedule": schedule(run_every=15 * 60),
                "options": {"expire_seconds": 15 * 60},
            },
        }
