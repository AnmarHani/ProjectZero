# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.app_config import OdAppConfig


class AiConfig(OdAppConfig):
    default = True
    name = "orgdesk.ai"
    label = "od_ai"
