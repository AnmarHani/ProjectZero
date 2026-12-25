# SPDX-License-Identifier: AGPL-3.0-only
"""Runs in the container of the API: whether every part of the app answers, and the API in the right version.

Prints what does not, and then ends with 1. With "--proxy" it asks only whether the proxy answers at all, because that
one sends everybody on to HTTPS.
"""

import http.client
import json
import os
import sys


def ask(host, port, path):
    connection = http.client.HTTPConnection(host, port, timeout=10)
    connection.request("GET", path)
    answer = connection.getresponse()
    return answer.status, answer.read()


def main(wanted):
    if wanted == "--proxy":
        ask("proxy", 80, "/")
        return
    status, body = ask("127.0.0.1", 8000, "/api/pz/health/ready")
    if status != 200:
        failed = [name for name, works in json.loads(body)["checks"].items() if not works and name != "backup_target"]
        sys.exit(print("the API cannot reach: " + ", ".join(failed)) or 1)
    # Visitors are not told the version, so it comes from the container itself.
    found = os.environ.get("PZ_VERSION")
    if wanted and found != wanted:
        sys.exit(print(f"it says that it is version {found or 'unknown'}") or 1)
    for host, port, path in (("web", 3000, "/"), ("admin", 3000, "/admin/"), ("live", 3000, "/live/health")):
        try:
            status = ask(host, port, path)[0]
        except OSError:
            status = 0
        if status != 200:
            sys.exit(print(f'"{host}" does not answer') or 1)


try:
    main(sys.argv[1])
except (OSError, ValueError, KeyError, http.client.HTTPException):
    print("the API does not answer")
    sys.exit(1)
