#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""The version of ProjectZero stands in the file VERSION and, for Docker Compose, in docker-compose.yml.

python3 deployments/projectzero/release/version.py 1.2.3     writes it into both
python3 deployments/projectzero/release/version.py --check   changes nothing, exits with 1 if something does not fit
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VERSION = re.compile(r"(0|[1-9]\d{0,4})(\.(0|[1-9]\d{0,4})){2}")
LINE = re.compile(r"^x-version: &version (.*)$", re.M)


def notes(version, root=ROOT):
    """What CHANGELOG.md says about a version."""
    parts = re.split(r"^## (.+)$", (root / "CHANGELOG.md").read_text(encoding="utf-8"), flags=re.M)
    return dict(zip(parts[1::2], (text.strip() for text in parts[2::2]))).get(version, "")


def check(root=ROOT):
    version = (root / "VERSION").read_text().strip()
    problems = [] if VERSION.fullmatch(version) else [f'VERSION: "{version}" is not a version such as 1.2.3']
    if LINE.findall((root / "deployments/projectzero/docker-compose.yml").read_text()) != [version]:
        problems.append(f"deployments/projectzero/docker-compose.yml: x-version is not {version}")
    if not notes(version, root):
        problems.append(f'CHANGELOG.md: there is nothing under "## {version}"')
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] != "--check":
        if not VERSION.fullmatch(sys.argv[1]):
            sys.exit(f'"{sys.argv[1]}" is not a version such as 1.2.3')
        (ROOT / "VERSION").write_text(sys.argv[1] + "\n")
        compose = ROOT / "deployments/projectzero/docker-compose.yml"
        compose.write_text(LINE.sub(f"x-version: &version {sys.argv[1]}", compose.read_text()))
    found = check()
    print("\n".join(found) or "The version is the same everywhere.")
    sys.exit(1 if found else 0)
