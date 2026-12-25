# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.ai import config
from projectzero.core import hooks


def ai_configured():
    """Plane's AI buttons are shown while text writing AI is enabled."""
    return config.for_capability("text")["enabled"]


hooks.register("ai_configured", ai_configured)
