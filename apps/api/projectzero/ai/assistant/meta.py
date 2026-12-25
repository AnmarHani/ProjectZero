# SPDX-License-Identifier: AGPL-3.0-only

"""What the panel needs to know before a person asks: how fast the AI server is, and what is left for them."""

from projectzero.ai import config, limits
from projectzero.ai.assistant import approvals, sight
from projectzero.core.errors import Conflict

# The actions of one plan.
MAX_STEPS = 50


def available(user, can_add=None):
    if can_add is None:
        can_add = sight.can_add_anywhere(user)
    kinds = ["personal.create"]
    if can_add:
        kinds.append("item.create")
        kinds.append("template.create")
        if sight.has_task_template(user):
            kinds.append("template.use")
    if approvals.available(user):
        kinds.append("request.approve")
    if sight.has_request_types(user):
        kinds.append("request.draft")
    return kinds


def shown(user):
    settings = config.for_capability("chat")
    if not settings["enabled"]:
        raise Conflict("ai_off", message_key="ai.ai_off")
    band, plan_seconds = speed()
    can_add = sight.can_add_anywhere(user)
    return {
        "speed": band,
        "plan_seconds": plan_seconds,
        "max_steps": MAX_STEPS,
        "left_this_hour": limits.left_this_hour(user.id),
        "places": {"can_add": can_add},
        "actions": available(user, can_add) if settings["allow_agentic"] else [],
    }


def speed():
    """(`fast`, `usable`, `slow` or `unknown`, the seconds that a plan of five actions takes), as last tested."""
    report = config.for_capability("chat")["last_test"] or {}
    return report.get("band", "unknown"), report.get("plan_seconds")
