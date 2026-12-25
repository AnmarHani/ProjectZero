# SPDX-License-Identifier: AGPL-3.0-only

import threading

from projectzero.core.app_config import PzAppConfig

STACK = 8 * 1024 * 1024


class CoreConfig(PzAppConfig):
    default = True
    name = "projectzero.core"
    label = "pz_core"

    def ready(self):
        super().ready()
        # Threads begin with 128 KB of stack on Alpine. Code in C that goes deep would end the process there, where with
        # this it raises an error that the request survives.
        threading.stack_size(STACK)

        from celery.schedules import crontab, schedule
        from django.db.models.signals import post_migrate

        from projectzero.core import after_commit, logs, privacy
        from plane.celery import app

        after_commit.install(app)
        privacy.silence(app)
        logs.keep_secrets()
        post_migrate.connect(privacy.after_migrate, sender=self)

        # Plane's scheduler copies these into its table when it starts. A run that could not start in time is
        # dropped, because the next one does the same work.
        app.conf.beat_schedule |= {
            "pz-run-due-jobs": {
                "task": "projectzero.core.tasks.run_due_jobs",
                "schedule": schedule(run_every=15),
                "options": {"expire_seconds": 15},
            },
            "pz-clean-jobs": {"task": "projectzero.core.tasks.clean_jobs", "schedule": crontab(hour=3, minute=10)},
        }
