# SPDX-License-Identifier: AGPL-3.0-only

"""What the machine has, as a container can read it."""

import shutil
from pathlib import Path

MEMINFO = Path("/proc/meminfo")


def memory():
    """`{"total", "available"}` in bytes, None for what cannot be read."""
    found = {}
    try:
        for line in MEMINFO.read_text().splitlines():
            name, _, value = line.partition(":")
            if name in ("MemTotal", "MemAvailable"):
                found[name] = int(value.split()[0]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return {"total": found.get("MemTotal"), "available": found.get("MemAvailable")}


def disk():
    """The bytes of the disk that holds the containers, or None."""
    try:
        usage = shutil.disk_usage("/")
    except OSError:
        return None
    return {"total": usage.total, "free": usage.free}
