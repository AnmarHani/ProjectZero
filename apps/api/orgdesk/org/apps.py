# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class OrgConfig(OdAppConfig):
    default = True
    name = "orgdesk.org"
    label = "od_org"

    def ready(self):
        super().ready()

        from celery.schedules import schedule
        from django.db.models.signals import post_migrate

        from orgdesk.core import hooks
        from orgdesk.org import access, changes, log_names, projector, roles
        from orgdesk.org.access import plane_filters
        from plane.celery import app

        hooks.register("can", access.can)
        for name in ("can_open", "readable", "visible_issue_ids"):
            hooks.register(name, getattr(access, name))
        hooks.register("names_for_log", log_names.names_for)
        for name in ("visible_issues", "all_visible", "visible_relations", "visible_activity"):
            hooks.register(name, getattr(plane_filters, name))
        post_migrate.connect(roles.seed, sender=self)
        changes.before_commit(lambda ch: projector.project(ch.affected_users))

        app.conf.beat_schedule |= {
            "od-projector-reconcile": {
                "task": "orgdesk.org.projector_tasks.reconcile",
                "schedule": schedule(run_every=60),
                "options": {"expire_seconds": 60},
            },
        }
