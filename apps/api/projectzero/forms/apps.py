# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.app_config import PzAppConfig


class FormsConfig(PzAppConfig):
    default = True
    name = "projectzero.forms"
    label = "pz_forms"

    def ready(self):
        super().ready()

        from celery.schedules import schedule

        from plane.celery import app

        app.conf.beat_schedule["pz-forms-upkeep"] = {
            "task": "projectzero.forms.upkeep.tick",
            "schedule": schedule(run_every=3600),
        }
        app.conf.beat_schedule["pz-forms-google"] = {
            "task": "projectzero.forms.google.tick",
            "schedule": schedule(run_every=600),
        }
