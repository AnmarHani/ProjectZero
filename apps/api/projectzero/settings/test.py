# SPDX-License-Identifier: AGPL-3.0-only

import os
from urllib.parse import urlsplit

from projectzero.settings import extend, import_plane

import_plane("plane.settings.test")

from plane.settings.test import *  # noqa: E402, F403

extend(globals())
# Our database is built with migrations and carries guards; Plane's reused one is not.
DATABASES["default"]["TEST"] = {"NAME": "test_projectzero"}  # noqa: F405
# Workers that run side by side must not empty or fill each other's cache, nor wait in each other's line for the AI
# server. Redis has sixteen databases.
_worker = int(os.environ.get("PYTEST_XDIST_WORKER", "gw0").removeprefix("gw"))
REDIS_URL = f"{urlsplit(REDIS_URL)._replace(path='').geturl()}/{_worker}"  # noqa: F405
CACHES["default"]["LOCATION"] = REDIS_URL  # noqa: F405
