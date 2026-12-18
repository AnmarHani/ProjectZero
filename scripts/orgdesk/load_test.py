#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only

"""The load test of NFR-01: many people at once ask what their screens ask most, and the 95th percentile is reported.

First fill a copy of the server and sign people in:

    python manage.py od_load_seed --yes --sessions load.json

Then, from any computer that reaches the server:

    python3 scripts/orgdesk/load_test.py --base https://desk.example.org --plan load.json

Each of the `--sessions` people asks one of the calls below, waits about `--pause` seconds, as a person reading a
screen does, and asks the next, for `--seconds`. The first `--warm-up` seconds are not counted. Only Python's own
library is used, so it runs wherever Python 3.10 or later does. Delete the plan file after the test: it signs people in.
"""

import argparse
import http.client
import json
import random
import sys
import threading
import time
import urllib.parse
from collections import defaultdict
from dataclasses import dataclass

LIMIT_SECONDS = 1.0  # NFR-01


@dataclass(frozen=True)
class Call:
    name: str
    path: str
    weight: int
    method: str = "GET"
    body: bool = False


W = "/api/workspaces/{slug}"
P = W + "/projects/{project}"
PAGE = "per_page=50&cursor=50:0:0"
# The twenty calls that the screens of a list and of a work item ask most, and how often, one against the other. A
# work item's comments come with its history: the comment list of its own is closed.
CALLS = (
    Call("me", "/api/users/me/", 3),
    Call("od_me", "/api/od/me/", 3),
    Call("workspaces", "/api/users/me/workspaces/", 1),
    Call("projects", W + "/projects/", 2),
    Call("workspace_members", W + "/members/", 1),
    Call("states", P + "/states/", 2),
    Call("project_members", P + "/members/", 2),
    Call("list_by_state", P + "/issues/?group_by=state_id&order_by=sort_order&" + PAGE, 4),
    Call("list_newest", P + "/issues/?order_by=-created_at&" + PAGE, 3),
    Call(
        "list_by_priority",
        P + "/issues/?group_by=priority&order_by=-updated_at&" + PAGE,
        2,
    ),
    Call("item", P + "/issues/{item}/", 4),
    Call("item_history", P + "/issues/{item}/history/", 2),
    Call("labels", P + "/issue-labels/", 2),
    Call("field_values", "/api/od/items/values/read/", 4, "POST", body=True),
    Call("fields", "/api/od/fields/?place={place}", 1),
    Call("your_work", W + "/issues/?assignees={user}&order_by=-updated_at&" + PAGE, 2),
    Call(
        "notifications",
        W + "/users/notifications/?type=assigned&per_page=30&cursor=30:0:0",
        1,
    ),
    Call("cycles", P + "/cycles/", 1),
    Call("modules", P + "/modules/", 1),
    Call("dashboards", "/api/od/dashboards/", 1),
)


def percentile(sorted_values, share):
    """Nearest rank: the smallest value with at least `share` of all values at or below it."""
    if not sorted_values:
        return None
    rank = max(1, -(-len(sorted_values) * share // 1))
    return sorted_values[int(rank) - 1]


def address(call, plan, session, project, item):
    place = urllib.parse.quote(json.dumps({"project": project["id"]}, separators=(",", ":")))
    return call.path.format(
        slug=plan["slug"],
        project=project["id"],
        item=item,
        user=session["user"],
        place=place,
    )


class Person(threading.Thread):
    def __init__(self, number, plan, session, options, until, record):
        super().__init__(daemon=True)
        self.rng = random.Random(number)
        self.plan, self.session, self.options, self.until, self.record = (
            plan,
            session,
            options,
            until,
            record,
        )
        target = urllib.parse.urlsplit(options.base)
        self.https, self.host = target.scheme == "https", target.netloc
        self.connection = None

    def connect(self):
        kind = http.client.HTTPSConnection if self.https else http.client.HTTPConnection
        return kind(self.host, timeout=self.options.timeout)

    def run(self):
        projects = [each for each in self.session["projects"] if each["items"]] or self.session["projects"]
        weights = [call.weight for call in CALLS]
        # Not all at once at the start.
        time.sleep(self.rng.uniform(0, self.options.pause))
        while time.monotonic() < self.until:
            call = self.rng.choices(CALLS, weights=weights)[0]
            project = self.rng.choice(projects)
            item = self.rng.choice(project["items"]) if project["items"] else ""
            if "{item}" in call.path and not item:
                continue
            self.ask(call, address(call, self.plan, self.session, project, item), project)
            time.sleep(self.rng.uniform(0.5, 1.5) * self.options.pause)

    def ask(self, call, path, project):
        headers = {
            "Cookie": f"{self.plan['cookie_name']}={self.session['cookie']}",
            "Accept": "application/json",
        }
        body = None
        if call.body:
            body = json.dumps({"ids": project["items"]})
            headers["Content-Type"] = "application/json"
        started = time.monotonic()
        try:
            self.connection = self.connection or self.connect()
            self.connection.request(call.method, path, body=body, headers=headers)
            response = self.connection.getresponse()
            response.read()
            status = response.status
            if response.getheader("Connection", "").lower() == "close":
                self.connection.close()
                self.connection = None
        except (OSError, http.client.HTTPException) as error:
            status = type(error).__name__
            if self.connection:
                self.connection.close()
            self.connection = None
        self.record(call.name, started, time.monotonic() - started, status)


class Results:
    def __init__(self, counted_from):
        self.counted_from = counted_from
        self.lock = threading.Lock()
        self.seconds = defaultdict(list)
        self.failed = defaultdict(lambda: defaultdict(int))

    def __call__(self, name, started, seconds, status):
        if started < self.counted_from:
            return
        with self.lock:
            if isinstance(status, int) and status < 400:
                self.seconds[name].append(seconds)
            else:
                self.failed[name][str(status)] += 1

    def summary(self, duration):
        rows, everything = [], []
        for call in CALLS:
            times = sorted(self.seconds[call.name])
            everything += times
            rows.append(
                {
                    "call": call.name,
                    "answered": len(times),
                    "failed": dict(self.failed[call.name]),
                    "median_ms": _ms(percentile(times, 0.5)),
                    "p95_ms": _ms(percentile(times, 0.95)),
                    "max_ms": _ms(times[-1] if times else None),
                }
            )
        everything.sort()
        p95 = percentile(everything, 0.95)
        failed = sum(sum(each.values()) for each in self.failed.values())
        return {
            "calls": rows,
            "answered": len(everything),
            "failed": failed,
            "per_second": round(len(everything) / duration, 1) if duration else None,
            "p95_ms": _ms(p95),
            "within_limit": p95 is not None and p95 <= LIMIT_SECONDS and not failed,
        }


def _ms(seconds):
    return None if seconds is None else round(seconds * 1000)


def report(summary, options, people):
    out = [
        f"{people} people for {options.seconds} s, after {options.warm_up} s of warm-up, about {options.pause} s "
        f"between calls: {summary['answered']} answers, {summary['per_second']} a second, {summary['failed']} failed.",
        "",
        f"{'call':<20}{'answered':>9}{'failed':>8}{'median':>9}{'p95':>9}{'max':>9}  (ms)",
    ]
    for row in summary["calls"]:
        failed = sum(row["failed"].values())
        out.append(
            f"{row['call']:<20}{row['answered']:>9}{failed:>8}"
            + "".join(f"{'-' if row[key] is None else row[key]:>9}" for key in ("median_ms", "p95_ms", "max_ms"))
        )
    for row in summary["calls"]:
        if row["failed"]:
            out.append(f"{row['call']} failed with {', '.join(f'{n} x {code}' for code, n in row['failed'].items())}")
    out.append("")
    verdict = "yes" if summary["within_limit"] else "no"
    out.append(
        f"NFR-01, 95% of answers within 1 s: {verdict}. The 95th percentile of all answers is {summary['p95_ms']} ms."
    )
    if summary["failed"]:
        out.append("Some calls failed, so the result does not count until they answer.")
    out.append(
        "NFR-02, a dashboard of 12 cards within 3 s: not measured. The cards' figures and sorting or grouping by a "
        "custom field are added to this test once the server has them."
    )
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--base",
        required=True,
        help="the server's address, for example https://desk.example.org",
    )
    parser.add_argument("--plan", required=True, help="the file that od_load_seed --sessions wrote")
    parser.add_argument("--sessions", type=int, default=50, help="how many people ask at once (50)")
    parser.add_argument(
        "--seconds",
        type=int,
        default=120,
        help="how long they ask, warm-up not counted (120)",
    )
    parser.add_argument(
        "--warm-up",
        type=int,
        default=15,
        help="seconds at the start that are not counted (15)",
    )
    parser.add_argument(
        "--pause",
        type=float,
        default=1.0,
        help="about how long a person waits between calls (1.0)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="seconds before a call counts as failed (30)",
    )
    parser.add_argument("--json", metavar="FILE", help="also write the figures to this file")
    options = parser.parse_args(argv)

    with open(options.plan) as file:
        plan = json.load(file)
    sessions = plan["sessions"][: options.sessions]
    if len(sessions) < options.sessions:
        parser.error(f"The plan signs in {len(sessions)} people; ask od_load_seed for --signed-in {options.sessions}.")

    start = time.monotonic()
    results = Results(counted_from=start + options.warm_up)
    until = start + options.warm_up + options.seconds
    people = [Person(number, plan, session, options, until, results) for number, session in enumerate(sessions)]
    for person in people:
        person.start()
    for person in people:
        person.join(timeout=max(0, until - time.monotonic()) + options.timeout + 5)
    summary = results.summary(options.seconds)
    print(report(summary, options, len(people)))
    if options.json:
        with open(options.json, "w") as file:
            json.dump(summary, file, indent=1)
    return 0 if summary["within_limit"] else 1


if __name__ == "__main__":
    sys.exit(main())
