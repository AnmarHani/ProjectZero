# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.app_config import PzAppConfig


class OrgConfig(PzAppConfig):
    default = True
    name = "projectzero.org"
    label = "pz_org"

    def ready(self):
        super().ready()

        from celery.schedules import crontab, schedule
        from django.db.models.signals import post_migrate

        from projectzero.core import hooks
        from projectzero.org import (
            access,
            changes,
            doc_access,
            invitations,
            log_names,
            password_tries,
            people,
            projector,
            roles,
            setup,
            team_joins,
        )
        from projectzero.org.access import machines, plane_filters
        from plane.celery import app

        hooks.register("confirm_timezone", people.confirm_timezone)
        hooks.register("personal_timezones", people.personal_timezones)
        hooks.register("needs_setup", setup.needed)
        hooks.register("clean_team_requests", team_joins.clean)
        hooks.register("check_password", password_tries.check)
        hooks.register("must_sign_in", invitations.must_sign_in)
        hooks.register("can", access.can)
        for name in ("can_open", "readable", "visible_issue_ids"):
            hooks.register(name, getattr(access, name))
        hooks.register("names_for_log", log_names.names_for)
        doc_access.register()
        for name in (
            "visible_issues",
            "all_visible",
            "visible_relations",
            "visible_activity",
            "hide_in_told",
            "hide_before_telling",
            "name_private",
        ):
            hooks.register(name, getattr(plane_filters, name))
        post_migrate.connect(roles.seed, sender=self)
        changes.at_start(machines.remember)
        changes.before_commit(machines.compare)
        changes.before_commit(lambda ch: projector.project(ch.affected_users))

        app.conf.beat_schedule |= {
            "pz-projector-reconcile": {
                "task": "projectzero.org.projector_tasks.reconcile",
                "schedule": schedule(run_every=60),
                "options": {"expire_seconds": 60},
            },
            # It asks nobody while the check is switched off, as it is from the start.
            "pz-check-releases": {
                "task": "projectzero.org.server_tasks.check_releases",
                "schedule": crontab(hour=6, minute=20),
            },
        }
