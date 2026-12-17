# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class ProjConfig(OdAppConfig):
    default = True
    name = "orgdesk.proj"
    label = "od_proj"
