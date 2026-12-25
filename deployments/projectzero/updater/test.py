#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""The updater knows two requests and refuses everything else. It needs jq.

python3 deployments/projectzero/updater/test.py
"""

import json
import os
import subprocess
import sys
from pathlib import Path

ID = "6f1c1c5e-3f0e-4b43-9d57-6a5a3c6f1f10"
GOOD = {"id": ID, "action": "update", "version": "1.2.3", "at": "2026-12-25T12:00:00Z"}
NOW = "1798200060"  # a minute later
REQUESTS = [
    (GOOD, f"{ID} update 1.2.3"),
    (GOOD | {"at": "2026-12-25T12:00:00.123456+00:00"}, f"{ID} update 1.2.3"),
    (GOOD | {"action": "backup", "version": ""}, f"{ID} backup"),
    (GOOD | {"action": "backup", "version": None}, f"{ID} backup"),
    *(
        (GOOD | changed, "")
        for changed in (
            {"action": "uninstall"},
            {"action": ["update"]},
            {"action": "backup", "version": "; id"},
            {"version": "1.2.3; touch /tmp/x"},
            {"version": "$(id)"},
            {"version": "1.2.3\n--skip-backup"},
            {"version": "--from"},
            {"version": "../../1.2.3"},
            {"version": "evil.example.com/x:1.2.3"},
            {"version": "01.2.3"},
            {"version": ""},
            {"version": 1.2},
            {"id": "$(id)"},
            {"id": f"{ID}\n"},
            {"id": None},
            {"at": "2026-12-25T11:50:00Z"},  # eleven minutes old
            {"at": "2099-01-01T00:00:00Z"},
            {"at": "today"},
            {"images": "evil.example.com"},
        )
    ),
    ({"action": "update"}, ""),
    ([GOOD], ""),
    (None, ""),
]
TEXTS = [(json.dumps(request), wanted) for request, wanted in REQUESTS]
TEXTS += [("", ""), ("not json", ""), (json.dumps(GOOD) * 2, ""), (json.dumps(GOOD)[:-1], "")]


def main():
    script = str(Path(__file__).resolve().parent / "updater.sh")
    wrong = 0
    for text, wanted in TEXTS:
        done = subprocess.run(
            ["sh", script, "check-request"], input=text, capture_output=True, text=True, env=os.environ | {"NOW": NOW}
        )
        if done.stdout.strip() != wanted or (done.returncode == 0) is not bool(wanted):
            print(f"WRONG {text}\n      {done.stdout}{done.stderr}")
            wrong += 1
    print(f"{len(TEXTS)} requests, {wrong} wrong.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
