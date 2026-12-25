#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Check that our web code says "start" and "end", not "left" and "right", so that pages mirror in Arabic.

    python3 scripts/projectzero/check_logical_classes.py [folder]

Plane's own files are converted when the stylesheet is built. Classes that stay physical on purpose end with
`pz-physical` in a comment on the same line.
"""

import re
import sys
from pathlib import Path

CLASS = re.compile(
    r"""(?<![\w-])-?(?:
        (?:scroll-)?[mp][lr]-[\w\[(]
      | (?:left|right)-(?:\d|\[|\(|px\b|auto\b|full\b)
      | (?:text|float|clear)-(?:left|right)\b(?!-)
      | border-[lr](?![\w])
      | rounded-(?:[lr]|[tb][lr])(?![\w])
    )""",
    re.X,
)
PROPERTY = re.compile(
    r"(?:^|[;{\s])(?:(?:margin|padding|border)-(?:left|right)[\w-]*|left|right|border-(?:top|bottom)-(?:left|right)-radius)\s*:"
    r"|text-align:\s*(?:left|right)"
)


def check(folder):
    found = []
    for path in sorted(Path(folder).rglob("*")):
        rule = {".tsx": CLASS, ".ts": CLASS, ".css": PROPERTY}.get(path.suffix)
        if not rule:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = rule.search(line)
            if match and "pz-physical" not in line:
                found.append(f"{path}:{number}: {match[0].strip()}")
    return found


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    problems = check(sys.argv[1] if len(sys.argv) > 1 else root / "apps/web/projectzero")
    print("\n".join(problems) or "Our web code mirrors.")
    sys.exit(1 if problems else 0)
