# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class OrgConfig(OdAppConfig):
    default = True
    name = "orgdesk.org"
    label = "od_org"

    def ready(self):
        super().ready()

        from django.db.models.signals import post_migrate

        from orgdesk.core import hooks
        from orgdesk.org import access, roles

        hooks.register("can", access.can)
        hooks.register("can_open", access.can_open)
        post_migrate.connect(roles.seed, sender=self)
