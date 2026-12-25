# SPDX-License-Identifier: AGPL-3.0-only

import os


def pytest_ignore_collect(collection_path, config):
    """Keep our tests out of Plane's own run, which has other settings and no migrations."""
    return True if os.environ.get("DJANGO_SETTINGS_MODULE") != "projectzero.settings.test" else None
