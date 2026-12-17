# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class CoreConfig(OdAppConfig):
    default = True
    name = "orgdesk.core"
    label = "od_core"

    def ready(self):
        super().ready()

        from celery.schedules import crontab, schedule
        from django.db.models.signals import post_migrate

        from orgdesk.core import after_commit, privacy
        from plane.celery import app

        after_commit.install(app)
        privacy.silence(app)
        post_migrate.connect(privacy.after_migrate, sender=self)

        # Plane's scheduler copies these into its table when it starts. A run that could not start in time is
        # dropped, because the next one does the same work.
        app.conf.beat_schedule |= {
            "od-run-due-jobs": {
                "task": "orgdesk.core.tasks.run_due_jobs",
                "schedule": schedule(run_every=15),
                "options": {"expire_seconds": 15},
            },
            "od-clean-jobs": {"task": "orgdesk.core.tasks.clean_jobs", "schedule": crontab(hour=3, minute=10)},
        }
