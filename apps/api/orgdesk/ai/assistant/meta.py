# SPDX-License-Identifier: AGPL-3.0-only

"""What the panel needs to know before a person asks: how fast the AI server is, and what is left for them."""

from orgdesk.ai import config, limits
from orgdesk.ai.assistant import sight
from orgdesk.core.errors import Conflict

# The actions of one plan.
MAX_STEPS = 50


def shown(user):
    if not config.get()["enabled"]:
        raise Conflict("ai_off", message_key="ai.ai_off")
    band, plan_seconds = speed()
    return {
        "speed": band,
        "plan_seconds": plan_seconds,
        "max_steps": MAX_STEPS,
        "left_this_hour": limits.left_this_hour(user.id),
        "places": {"can_add": sight.can_add_anywhere(user)},
    }


def speed():
    """(`fast`, `usable`, `slow` or `unknown`, the seconds that a plan of five actions takes), as last tested."""
    report = config.get()["last_test"] or {}
    return report.get("band", "unknown"), report.get("plan_seconds")
