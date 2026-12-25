#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only

"""The load test: many people at once ask what their screens ask most, and the 95th percentile is reported.

The current mixed workload lives in load_replay.py. Run this legacy read-only workload in the same isolated
container against the local synthetic workspace, using the session file made by pz_load_seed.

    python /load/load_test.py --base http://127.0.0.1:8765 --plan /tmp/load.json

Each of the `--sessions` people asks one of the calls below, waits about `--pause` seconds, as a person reading a
screen does, and asks the next, for `--seconds`. The first `--warm-up` seconds are not counted. Only Python's own
library is used, so it runs wherever Python 3.10 or later does. Delete the plan file after the test: it signs people in.
"""

import argparse
import http.client
import json
import random
import statistics
import sys
import threading
import time
import urllib.parse
from collections import defaultdict
from dataclasses import dataclass

LIMIT_SECONDS = 1.0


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
# The twenty-two calls that the screens of a list and of a work item ask most, and how often, one against the other. A
# work item's comments come with its history: the comment list of its own is closed.
CALLS = (
    Call("me", "/api/users/me/", 3),
    Call("pz_me", "/api/pz/me/", 3),
    Call("workspaces", "/api/users/me/workspaces/", 1),
    Call("projects", W + "/projects/", 2),
    Call("workspace_members", W + "/members/", 1),
    Call("states", P + "/states/", 2),
    Call("project_members", P + "/members/", 2),
    Call(
        "list_by_state", P + "/issues/?group_by=state_id&order_by=sort_order&" + PAGE, 4
    ),
    Call("list_newest", P + "/issues/?order_by=-created_at&" + PAGE, 3),
    Call(
        "list_by_priority",
        P + "/issues/?group_by=priority&order_by=-updated_at&" + PAGE,
        2,
    ),
    Call("item", P + "/issues/{item}/", 4),
    Call("item_history", P + "/issues/{item}/history/", 2),
    Call("labels", P + "/issue-labels/", 2),
    Call("field_values", "/api/pz/items/values/read/", 4, "POST", body=True),
    Call("fields", "/api/pz/fields/?place={place}", 1),
    Call("your_work", W + "/issues/?assignees={user}&order_by=-updated_at&" + PAGE, 2),
    Call(
        "notifications",
        W + "/users/notifications/?type=assigned&per_page=30&cursor=30:0:0",
        1,
    ),
    Call("cycles", P + "/cycles/", 1),
    Call("modules", P + "/modules/", 1),
    Call("dashboards", "/api/pz/dashboards/", 1),
    # A list grouped by a field of choices, and one sorted by a number field.
    Call(
        "list_by_field",
        P + "/issues/?group_by=customproperty_{dropdown}&order_by=sort_order&" + PAGE,
        2,
    ),
    Call("list_sorted_by_field", P + "/issues/?order_by=-customproperty_{number}&" + PAGE, 2),
)


def percentile(sorted_values, share):
    """Nearest rank: the smallest value with at least `share` of all values at or below it."""
    if not sorted_values:
        return None
    rank = max(1, -(-len(sorted_values) * share // 1))
    return sorted_values[int(rank) - 1]


def address(call, plan, session, project, item):
    place = urllib.parse.quote(
        json.dumps({"project": project["id"]}, separators=(",", ":"))
    )
    return call.path.format(
        slug=plan["slug"],
        project=project["id"],
        item=item,
        user=session["user"],
        place=place,
        **plan["field_kinds"],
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
        self.extra_headers = {}

    def connect(self):
        kind = http.client.HTTPSConnection if self.https else http.client.HTTPConnection
        return kind(self.host, timeout=self.options.timeout)

    def run(self):
        projects = [
            each for each in self.session["projects"] if each["items"]
        ] or self.session["projects"]
        weights = [call.weight for call in CALLS]
        # Not all at once at the start.
        time.sleep(self.rng.uniform(0, self.options.pause))
        while time.monotonic() < self.until:
            call = self.rng.choices(CALLS, weights=weights)[0]
            project = self.rng.choice(projects)
            item = self.rng.choice(project["items"]) if project["items"] else ""
            if "{item}" in call.path and not item:
                continue
            self.ask(
                call, address(call, self.plan, self.session, project, item), project
            )
            time.sleep(self.rng.uniform(0.5, 1.5) * self.options.pause)

    def body_for(self, call, project):
        return {"ids": project["items"]} if call.body else None

    def ask(self, call, path, project):
        headers = {
            "Cookie": f"{self.plan['cookie_name']}={self.session['cookie']}",
            "Accept": "application/json",
            **self.extra_headers,
        }
        body = self.body_for(call, project)
        if body is not None:
            body = json.dumps(body)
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
    def __init__(self, counted_from, calls=CALLS):
        self.calls = calls
        self.counted_from = counted_from
        self.lock = threading.Lock()
        self.seconds = defaultdict(list)
        self.failed = defaultdict(lambda: defaultdict(int))

    def __call__(self, name, started, seconds, status):
        if started < self.counted_from:
            return
        with self.lock:
            if isinstance(status, int) and 200 <= status < 300:
                self.seconds[name].append(seconds)
            else:
                self.failed[name][str(status)] += 1

    def summary(self, duration):
        rows, everything = [], []
        for call in self.calls:
            times = sorted(self.seconds[call.name])
            everything += times
            rows.append(
                {
                    "call": call.name,
                    "answered": len(times),
                    "failed": dict(self.failed[call.name]),
                    "median_ms": _ms(statistics.median(times)) if times else None,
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
        (
            f"{people} people for {options.seconds} s, after {options.warm_up} s of warm-up, about {options.pause} s "
            f"between calls: {summary['answered']} answers, {summary['per_second']} a second, {summary['failed']} failed."
        ),
        "",
        f"{'call':<20}{'answered':>9}{'failed':>8}{'median':>9}{'p95':>9}{'max':>9}  (ms)",
    ]
    for row in summary["calls"]:
        failed = sum(row["failed"].values())
        out.append(
            f"{row['call']:<20}{row['answered']:>9}{failed:>8}"
            + "".join(
                f"{'-' if row[key] is None else row[key]:>9}"
                for key in ("median_ms", "p95_ms", "max_ms")
            )
        )
    for row in summary["calls"]:
        if row["failed"]:
            out.append(
                f"{row['call']} failed with {', '.join(f'{n} x {code}' for code, n in row['failed'].items())}"
            )
    out.append("")
    verdict = "yes" if summary["within_limit"] else "no"
    out.append(
        f"Speed, 95% of answers within 1 s: {verdict}. The 95th percentile of all answers is {summary['p95_ms']} ms."
    )
    if summary["failed"]:
        out.append("Some calls failed, so the result does not count until they answer.")
    out.append(
        "Speed, a dashboard of 12 cards within 3 s: not measured here. Lists grouped and sorted by a custom field are "
        "in the calls above."
    )
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--base",
        required=True,
        help="the synthetic server's address, for example http://127.0.0.1:8765",
    )
    parser.add_argument(
        "--plan", required=True, help="the file that pz_load_seed --sessions wrote"
    )
    parser.add_argument(
        "--sessions", type=int, default=50, help="how many people ask at once (50)"
    )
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
    parser.add_argument(
        "--json", metavar="FILE", help="also write the figures to this file"
    )
    options = parser.parse_args(argv)

    with open(options.plan) as file:
        plan = json.load(file)
    url = urllib.parse.urlsplit(options.base)
    if not (
        url.port
        and url.port >= 1024
        and options.base.rstrip("/") == f"http://127.0.0.1:{url.port}"
        and plan.get("synthetic") is True
        and plan.get("slug") == "projectzero-load"
    ):
        parser.error("Use the local synthetic load workspace.")
    sessions = plan["sessions"][: options.sessions]
    if len(sessions) < options.sessions:
        parser.error(
            f"The plan signs in {len(sessions)} people; ask pz_load_seed for --signed-in {options.sessions}."
        )

    start = time.monotonic()
    results = Results(counted_from=start + options.warm_up)
    until = start + options.warm_up + options.seconds
    people = [
        Person(number, plan, session, options, until, results)
        for number, session in enumerate(sessions)
    ]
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
