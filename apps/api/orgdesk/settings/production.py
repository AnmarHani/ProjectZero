# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.settings import extend, import_plane

import_plane("plane.settings.production")

from plane.settings.production import *  # noqa: E402, F403

extend(globals())
