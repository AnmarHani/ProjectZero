# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class OrgConfig(OdAppConfig):
    default = True
    name = "orgdesk.org"
    label = "od_org"
