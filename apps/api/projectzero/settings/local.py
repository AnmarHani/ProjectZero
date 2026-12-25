# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.settings import extend, import_plane

import_plane("plane.settings.local")

from plane.settings.local import *  # noqa: E402, F403

extend(globals())
