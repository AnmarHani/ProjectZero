# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.app_config import PzAppConfig


class ApiConfig(PzAppConfig):
    default = True
    name = "projectzero.api"
    label = "pz_api"
