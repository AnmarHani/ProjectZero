# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class AiConfig(OdAppConfig):
    default = True
    name = "orgdesk.ai"
    label = "od_ai"

    def ready(self):
        super().ready()

        from django.db.models.signals import post_migrate

        from orgdesk.ai import config

        post_migrate.connect(config.ensure_keys, sender=self)
