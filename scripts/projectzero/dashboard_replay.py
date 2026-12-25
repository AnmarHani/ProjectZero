# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Measure the last of twelve saved card responses on the disposable synthetic stack."""

import argparse
import http.client
import json
import os
import re
import statistics
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import load_replay as replay
from load_test import Results, percentile

ROLES = {"member", "manager", "department"}
KINDS = Counter(number=3, bar=3, line=2, pie=1, table=2, progress=1)
LIMIT = 3


def validate(plan, base, sessions):
    replay.validate(base, plan, sessions)
    dashboard = plan["dashboard"]
    cards = dashboard["cards"]
    viewers = dashboard["viewers"]
    UUID(dashboard["id"])
    if (
        Counter(c["kind"] for c in cards) != KINDS
        or len({UUID(c["id"]) for c in cards}) != 12
        or len({c["name"] for c in cards}) != 12
        or not all(re.fullmatch(r"[a-z0-9_-]{1,64}", c["name"]) for c in cards)
    ):
        raise ValueError("Expected twelve distinct synthetic cards.")
    users = {UUID(v["user"]) for v in viewers}
    if (
        len(viewers) != 3
        or {v["role"] for v in viewers} != ROLES
        or len(users) != 3
        or users.intersection(UUID(v["user"]) for v in plan["sessions"][:sessions])
    ):
        raise ValueError(
            "Use three distinct dashboard readers outside the background sessions."
        )
    return dashboard


def fetch(base, path, kind, headers, barrier, refresh):
    client = http.client.HTTPConnection(urlsplit(base).netloc, timeout=30)
    barrier.wait(timeout=15)
    started = time.monotonic()
    failure = None
    count = None
    try:
        client.request(
            "POST",
            path,
            body=json.dumps({"filters": {}, "refresh": refresh}),
            headers={
                **headers,
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        response = client.getresponse()
        raw = response.read()
        if response.status != 200:
            failure = f"http_{response.status}"
        else:
            data = json.loads(raw)
            if data.get("error"):
                failure = "card_" + data["error"]["code"]
            elif data.get("kind") != kind or type(data["total"]["count"]) is not int:
                failure = "unexpected_result"
            else:
                count = data["total"]["count"]
    except (
        OSError,
        http.client.HTTPException,
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
    ) as error:
        failure = type(error).__name__
    finally:
        client.close()
    return started, time.monotonic(), failure, count


def measure(samples):
    if not samples:
        return {"samples": 0, "median_ms": None, "p95_ms": None}
    return {
        "samples": len(samples),
        "median_ms": round(statistics.median(samples) * 1000),
        "p95_ms": round(percentile(sorted(samples), 0.95) * 1000),
    }


def rounds(options, dashboard, readers, workers=()):
    """Collect full rounds only. A fast error does not count as a fast dashboard."""
    report = {}
    with ThreadPoolExecutor(max_workers=12) as pool:
        for role, headers in readers.items():
            durations, samples, failures, counts = (
                [],
                defaultdict(list),
                defaultdict(Counter),
                {},
            )
            cold = None
            for index in range(options.rounds):
                if any(not worker.is_alive() for worker in workers):
                    raise RuntimeError(
                        "A background session ended before the last round."
                    )
                sync = threading.Barrier(12)
                tasks = {
                    c["name"]: pool.submit(
                        fetch,
                        options.base,
                        f"/api/pz/dashboards/{dashboard['id']}/cards/{c['id']}/data/",
                        c["kind"],
                        headers,
                        sync,
                        index == 0,
                    )
                    for c in dashboard["cards"]
                }
                replies = {name: task.result() for name, task in tasks.items()}
                for name, (start, end, error, count) in replies.items():
                    if error:
                        failures[name][error] += 1
                    else:
                        samples[name].append(end - start)
                        counts.setdefault(name, count)
                if not any(r[2] for r in replies.values()):
                    durations.append(
                        max(r[1] for r in replies.values())
                        - min(r[0] for r in replies.values())
                    )
                    if index == 0:
                        cold = round(durations[-1] * 1000)
            stats = measure(durations)
            stats["refresh_ms"] = cold
            stats["within_limit"] = (
                len(durations) == options.rounds
                and percentile(sorted(durations), 0.95) <= LIMIT
            )
            stats["cards"] = {
                c["name"]: measure(samples[c["name"]]) for c in dashboard["cards"]
            }
            stats["errors"] = dict(failures)
            stats["first_counts"] = counts
            report[role] = stats
            print(
                f"{role} / {len(workers)} background sessions / {len(durations)} full rounds / p95 {stats['p95_ms']} ms"
            )
            if failures:
                print(dict(failures))
    return report


def loaded(options, plan, dashboard, readers):
    sessions = plan["sessions"][: options.sessions]
    auth = [replay.authenticate(options.base, plan, user) for user in sessions]
    record = Results(time.monotonic() + options.warm_up, calls=replay.CALLS)
    workers = []
    try:
        for n, user in enumerate(sessions):
            worker = replay.Person(
                n, plan, user, options, record.counted_from + 1800, record
            )
            worker.extra_headers = auth[n]
            worker.start()
            workers.append(worker)
        time.sleep(options.warm_up)
        measured = rounds(options, dashboard, readers, workers)
        elapsed = time.monotonic() - record.counted_from
    finally:
        for worker in workers:
            worker.until = 0
        for worker in workers:
            worker.join()
    if any(not getattr(worker, "finished", False) for worker in workers):
        raise RuntimeError("A background worker failed.")
    return measured, record.summary(elapsed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", dest="base", default="http://127.0.0.1:8765")
    parser.add_argument("--plan", type=Path, default=Path("/tmp/load.json"))
    parser.add_argument("--json", type=Path, default=Path("/results/dashboard.json"))
    parser.add_argument("--smoke", action="store_true")
    options = parser.parse_args()
    options.sessions = 1 if options.smoke else 50
    options.rounds = 1 if options.smoke else 20
    options.warm_up = 1 if options.smoke else 15
    options.timeout, options.pause = 30, 1
    if os.environ.get("PZ_SYNTHETIC_LOAD") != "yes":
        parser.error("Run in the isolated synthetic load container.")
    plan = json.loads(options.plan.read_text())
    try:
        dashboard = validate(plan, options.base, options.sessions)
        readers = {
            v["role"]: replay.authenticate(options.base, plan, v)
            for v in dashboard["viewers"]
        }
    except (KeyError, ValueError, OSError, http.client.HTTPException) as error:
        parser.error(f"Replay refused. {error}")
    alone = rounds(options, dashboard, readers)
    busy, background = loaded(options, plan, dashboard, readers)
    result = {
        "size": plan["size"],
        "rounds": options.rounds,
        "background_sessions": options.sessions,
        "alone": alone,
        "loaded": busy,
        "background": background,
        "complete": all(
            not row["errors"] and any(row["first_counts"].values())
            for group in (alone, busy)
            for row in group.values()
        )
        and not background["failed"],
    }
    for mode, reports in (("alone", alone), ("loaded", busy)):
        for role, summary in reports.items():
            for key, entry in [*summary["cards"].items(), ("dashboard", summary)]:
                print(
                    f"| {mode} | {role} | {key} | {entry['median_ms']} | {entry['p95_ms']} |"
                )
    options.json.write_text(json.dumps(result, indent=2) + "\n")
    return int(not result["complete"])


if __name__ == "__main__":
    raise SystemExit(main())
