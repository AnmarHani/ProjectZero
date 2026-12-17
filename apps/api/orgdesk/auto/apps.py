# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class AutoConfig(OdAppConfig):
    default = True
    name = "orgdesk.auto"
    label = "od_auto"
