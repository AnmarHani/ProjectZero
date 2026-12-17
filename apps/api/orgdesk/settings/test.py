# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.settings import extend, import_plane

import_plane("plane.settings.test")

from plane.settings.test import *  # noqa: E402, F403

extend(globals())
# Our database is built with migrations and carries guards; Plane's reused one is not.
DATABASES["default"]["TEST"] = {"NAME": "test_orgdesk"}  # noqa: F405
