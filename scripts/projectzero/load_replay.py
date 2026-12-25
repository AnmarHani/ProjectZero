#!/usr/bin/env python3
# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Replay a synthetic work day inside the disposable load container. See docs/development/load-test.md."""

import argparse
import http.client
import json
import math
import re
import time
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit

import load_test as base

# Keep the read-only baseline's paths and weights where both workloads ask the same question.
CALLS = tuple(
    call
    for call in base.CALLS
    if call.name not in {"workspaces", "cycles", "modules", "dashboards"}
) + (
    base.Call("home", "/api/pz/me/work-tabs/", 3),
    base.Call("search", base.W + "/search/?search=review&project_id={project}", 2),
    base.Call("create", base.P + "/issues/", 1, "POST"),
    base.Call("edit", base.P + "/issues/{item}/", 1, "PATCH"),
)


def validate(target, plan, count):
    url = urlsplit(target)
    if not (
        url.scheme == "http"
        and url.hostname == "127.0.0.1"
        and url.port
        and url.port >= 1024
        and target.rstrip("/") == f"http://127.0.0.1:{url.port}"
    ):
        raise ValueError("Use http://127.0.0.1 and the isolated worker's port.")
    if plan.get("synthetic") is not True or plan.get("slug") != "projectzero-load":
        raise ValueError(
            "The session file must belong to the synthetic load workspace."
        )
    if not 1 <= count <= len(plan["sessions"]):
        raise ValueError("Create enough seeded sessions before running the replay.")
    for session in plan["sessions"][:count]:
        if not session["projects"] or not all(
            project["items"] for project in session["projects"]
        ):
            raise ValueError("Each seeded project needs work items.")


def authenticate(target, plan, session):
    """Check each seed-issued session and fetch a CSRF token before the measured calls."""
    cookie = f"{plan['cookie_name']}={session['cookie']}"
    connection = http.client.HTTPConnection(urlsplit(target).netloc, timeout=15)
    try:

        def get(path):
            connection.request(
                "GET", path, headers={"Cookie": cookie, "Accept": "application/json"}
            )
            reply = connection.getresponse()
            if reply.status != 200:
                raise ValueError(f"Session check failed at {path} ({reply.status}).")
            return json.loads(reply.read()), reply

        user, _ = get("/api/users/me/")
        if user.get("id") != session["user"] or not re.fullmatch(
            r"load-person-[0-9]{3,}@example[.]org", user.get("email", "")
        ):
            raise ValueError("The server did not recognize the synthetic person.")
        token, response = get("/auth/get-csrf-token/")
        cookies = SimpleCookie()
        for key, value in response.getheaders():
            if key.lower() == "set-cookie":
                cookies.load(value)
        csrf = cookies["csrftoken"].value
        return {
            "Cookie": f"{cookie}; csrftoken={csrf}",
            "X-CSRFToken": token["csrf_token"],
        }
    finally:
        connection.close()


class Person(base.Person):
    def body_for(self, call, project):
        if call.name == "create":
            return {"name": f"Load review {self.rng.randrange(1_000_000)}"}
        if call.name == "edit":
            return {"priority": self.rng.choice(["low", "medium", "high"])}
        return super().body_for(call, project)

    def run(self):
        try:
            weights = [call.weight for call in CALLS]
            time.sleep(self.rng.random() * self.options.pause)
            while time.monotonic() < self.until:
                call = self.rng.choices(CALLS, weights=weights)[0]
                project = self.rng.choice(self.session["projects"])
                item = self.rng.choice(project["items"])
                self.ask(
                    call,
                    base.address(call, self.plan, self.session, project, item),
                    project,
                )
                time.sleep(self.rng.uniform(0.5, 1.5) * self.options.pause)
            self.finished = True
        finally:
            if self.connection:
                self.connection.close()


def report(summary, without=None):
    previous = (
        {row["call"]: row["p95_ms"] for row in without["calls"]} if without else {}
    )
    print(
        "| Call | Answers | Failed | Median ms | p95 ms | Within 1 s | Gate cost ms |"
    )
    print("| --- | ---: | ---: | ---: | ---: | --- | ---: |")
    for row in summary["calls"]:
        failed = sum(row["failed"].values())
        p95, reference = row["p95_ms"], previous.get(row["call"])
        delta = p95 - reference if p95 is not None and reference is not None else "n/a"
        result = (
            "invalid"
            if failed or p95 is None
            else "yes"
            if row["within_limit"]
            else "no"
        )
        print(
            f"| {row['call']} | {row['answered']} | {failed} | {row['median_ms']} | {p95} | {result} | {delta} |"
        )
    verdict = (
        "invalid"
        if not summary["complete"]
        else "met"
        if summary["within_limit"]
        else "missed"
    )
    print(f"Overall p95 {summary['p95_ms']} ms. Timing limit {verdict}.")
    for row in summary["calls"]:
        if row["failed"]:
            print(row["call"], row["failed"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", dest="base", required=True)
    parser.add_argument("--plan", type=Path, default=Path("load.json"))
    parser.add_argument("--sessions", type=int, default=50)
    parser.add_argument("--minutes", type=float, default=5)
    parser.add_argument("--warm-up", type=int, default=15)
    parser.add_argument("--pause", type=float, default=1)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--gate", choices=("on", "off"), default="on")
    parser.add_argument("--compare-without-gate", type=Path)
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="exercise each call exactly once and skip timing claims",
    )
    options = parser.parse_args()
    duration = options.minutes * 60
    if not (
        math.isfinite(duration)
        and duration > 0
        and options.warm_up >= 0
        and math.isfinite(options.pause)
        and options.pause >= 0
        and options.timeout > 0
    ):
        parser.error(
            "Use a positive duration and timeout, and nonnegative warm-up and pause."
        )
    plan = json.loads(options.plan.read_text())
    try:
        validate(options.base, plan, options.sessions)
        sessions = plan["sessions"][: options.sessions]
        headers = [authenticate(options.base, plan, session) for session in sessions]
    except (OSError, ValueError, KeyError, http.client.HTTPException) as error:
        parser.error(f"Replay refused. {error}")
    if options.smoke:
        results = base.Results(0, calls=CALLS)
        session = sessions[0]
        client = Person(0, plan, session, options, 0, results)
        client.extra_headers = headers[0]
        project = session["projects"][0]
        for call in CALLS:
            client.ask(
                call,
                base.address(call, plan, session, project, project["items"][0]),
                project,
            )
        if client.connection:
            client.connection.close()
        summary = results.summary(0)
        for row in summary["calls"]:
            if row["failed"]:
                print(row["call"], row["failed"])
        print(f"Smoke check. {summary['answered']} of {len(CALLS)} calls succeeded.")
        return int(summary["answered"] != len(CALLS))
    settings = {
        "sessions": options.sessions,
        "minutes": options.minutes,
        "warm_up": options.warm_up,
        "pause": options.pause,
        "timeout": options.timeout,
        "size": plan.get("size"),
    }
    without = None
    if options.compare_without_gate:
        without = json.loads(options.compare_without_gate.read_text())
        if (
            options.gate != "on"
            or without.get("gate") != "off"
            or not without.get("complete")
            or without.get("settings") != settings
        ):
            parser.error("The comparison needs a complete run with the same workload.")
    results = base.Results(time.monotonic() + options.warm_up, calls=CALLS)
    until = results.counted_from + duration
    workers = [
        Person(n, plan, session, options, until, results)
        for n, session in enumerate(sessions)
    ]
    for worker, signed_in in zip(workers, headers):
        worker.extra_headers = signed_in
        worker.start()
    for worker in workers:
        worker.join()
    if not all(getattr(worker, "finished", False) for worker in workers):
        parser.error("A replay worker stopped early. Discard the result.")
    summary = results.summary(duration)
    summary["gate"] = options.gate
    summary["settings"] = settings
    summary["complete"] = not summary["failed"] and all(
        row["answered"] for row in summary["calls"]
    )
    for row in summary["calls"]:
        values = sorted(results.seconds[row["call"]])
        row["within_limit"] = (
            bool(values) and not row["failed"] and base.percentile(values, 0.95) <= 1
        )
    if options.json:
        options.json.write_text(json.dumps(summary, indent=2) + "\n")
    report(summary, without)
    return 0 if summary["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
