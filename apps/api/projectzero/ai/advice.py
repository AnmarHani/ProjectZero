# SPDX-License-Identifier: AGPL-3.0-only

"""What we would set as limits, and why. Every number comes from the last test of a connection in use or from what was
used, and where they do not say, there is no number."""

from pathlib import Path

from projectzero.ai import config
from projectzero.ai.connection_models import CAPABILITIES

MEMINFO, CONTAINER = Path("/proc/meminfo"), Path("/sys/fs/cgroup/memory.max")
# Fewer requests than this in 24 hours say nothing about a usual day.
ENOUGH_USE = 20
# What the settings accept.
MOST_PARALLEL, LEAST_CONTEXT, MOST_CONTEXT, MOST_HOURLY, MOST_DAILY = 100, 1024, 2_000_000, 1000, 100_000


def recommended(used):
    """For each limit a `value`, or None, and the `reason`, whose words are in the web app. 0 is unlimited."""
    found = [config.for_capability(capability) for capability in CAPABILITIES]
    in_use = [settings for settings in found if settings["enabled"]]
    own = [settings for settings in in_use if not settings["is_external"]]
    return {**_of_the_server(in_use, own), "organization_daily": _daily(in_use, own, used)}


def _of_the_server(in_use, own):
    names = ("parallel", "context_tokens", "per_person_hourly")
    if not in_use:
        return dict.fromkeys(names, _none("nothing_connected"))
    if not own:
        return dict.fromkeys(names, _none("provider"))
    for settings in own:
        # A test that failed has no speed.
        if (settings["last_test"] or {}).get("plan_seconds") is None:
            return dict.fromkeys(names, _none("untested", name=settings["connection_name"] or settings["model"]))
    reports = [settings["last_test"] for settings in own]
    return {
        "parallel": _told(reports, "slots", 1, MOST_PARALLEL),
        "context_tokens": _told(reports, "context_tokens", LEAST_CONTEXT, MOST_CONTEXT),
        "per_person_hourly": _hourly(max(report["plan_seconds"] for report in reports)),
    }


def _told(reports, name, least, most):
    """The smallest number that the servers say about themselves. One limit is for all of them."""
    value = min(report.get(name) or 0 for report in reports)
    return {"value": min(value, most), "reason": name} if value >= least else _none("not_told")


def _hourly(seconds):
    """A person gets one answer at a time, so the speed says how many fit into an hour. Half leaves room for others."""
    seconds = max(seconds, 1)
    fit = max(3600 // seconds, 1)
    return {"value": min(max(fit // 2, 1), MOST_HOURLY), "reason": "speed", "seconds": seconds, "most": fit}


def _daily(in_use, own, used):
    if not in_use:
        return _none("nothing_connected")
    if len(own) == len(in_use):
        return {"value": 0, "reason": "own_server"}
    if used < ENOUGH_USE:
        return _none("cost")
    return {"value": min(used * 2, MOST_DAILY), "reason": "use", "used": used}


def _none(reason, **more):
    return {"value": None, "reason": reason, **more}


def memory():
    """The bytes of this machine and those that the app's container may use, 0 when it has no limit of its own. None is
    for what cannot be read here."""
    return {"machine": _machine(), "container": _container()}


def _machine():
    try:
        for line in MEMINFO.read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def _container():
    try:
        most = CONTAINER.read_text().strip()
        return 0 if most == "max" else int(most)
    except (OSError, ValueError):
        return None
