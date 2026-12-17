# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.ai import config
from orgdesk.core import hooks


def ai_configured():
    """Plane's AI buttons are shown while this is true."""
    return config.get()["enabled"]


hooks.register("ai_configured", ai_configured)
