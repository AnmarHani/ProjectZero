# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class ReqConfig(OdAppConfig):
    default = True
    name = "orgdesk.req"
    label = "od_req"

    def ready(self):
        super().ready()
        from orgdesk.org.access import scoped
        from orgdesk.req import scope

        scoped.register_source("requests", scope.requests)
