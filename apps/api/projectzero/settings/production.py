# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.settings import extend, import_plane, refuse_known_secrets

import_plane("plane.settings.production")

from plane.settings.production import *  # noqa: E402, F403

refuse_known_secrets(globals())
extend(globals())
