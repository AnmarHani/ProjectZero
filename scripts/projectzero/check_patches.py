#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Check that scripts/projectzero/PATCHES.md and the PROJECTZERO-PATCH markers in Plane's files agree.

    python3 scripts/projectzero/check_patches.py [repository folder]

Prints one line per mismatch, starting with the patch ID and the file, and then exits with 1.
"""

import os
import re
import sys
from pathlib import Path

SKIPPED = {
    "node_modules", "venv", "__pycache__", "dist", "build", "tmp",
    # Ours, so nothing in them is a patch.
    "docs", "projectzero",
}  # fmt: skip
MARKER = re.compile(r"PROJECTZERO-PATCH\(([A-Z]+\d+)\)(?: (begin|end)\b)?")
# The formatter pads the columns with spaces.
ROW = re.compile(r"^\| ([A-Z]+\d+) *\| `([^`]+)` *\|.*\| (planned|partly|done) *\|$")


def read_markers(root):
    """{(id, file): ["begin", "end", ""]} for every marker, in the order they appear."""
    markers = {}
    for folder, names, files in os.walk(root):
        names[:] = [name for name in names if name not in SKIPPED and not name.startswith(".")]
        for name in files:
            path = Path(folder, name)
            if path.is_symlink():
                continue
            data = path.read_bytes()
            if b"PROJECTZERO-PATCH" not in data:
                continue
            file = path.relative_to(root).as_posix()
            for patch, kind in MARKER.findall(data.decode("utf-8", "replace")):
                markers.setdefault((patch, file), []).append(kind)
    return markers


def read_register(root):
    """{(id, file): state} for every row of the register."""
    lines = (Path(root) / "scripts/projectzero/PATCHES.md").read_text(encoding="utf-8").splitlines()
    return {(m[1], m[2]): m[3] for m in map(ROW.match, lines) if m}


def check(root):
    markers, register = read_markers(root), read_register(root)
    problems = [] if register else ["scripts/projectzero/PATCHES.md has no rows"]
    for (patch, file), kinds in markers.items():
        state = register.get((patch, file))
        if state is None:
            problems.append(f"{patch} {file}: has a marker but no row in scripts/projectzero/PATCHES.md")
        elif state == "planned":
            problems.append(f"{patch} {file}: has a marker, but its row says planned")
        pairs = [kind for kind in kinds if kind]
        if pairs != ["begin", "end"] * (len(pairs) // 2):
            problems.append(f"{patch} {file}: begin and end markers do not pair up")
    for (patch, file), state in register.items():
        if state != "planned" and (patch, file) not in markers:
            problems.append(f"{patch} {file}: the row says {state}, but the file has no marker")
    return sorted(problems)


if __name__ == "__main__":
    found = check(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2])
    print("\n".join(found) or "All patches are registered.")
    sys.exit(1 if found else 0)
