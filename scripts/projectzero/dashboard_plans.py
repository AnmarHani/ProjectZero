# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Run after timing only. Explain the actual scoped queries of the slowest three cards."""

import json
import os
from pathlib import Path
from uuid import UUID

import django


def main():
    if os.environ.get("DJANGO_SETTINGS_MODULE") != "load_settings":
        raise RuntimeError("Use the isolated load container.")
    django.setup()
    from django.db import connection
    from projectzero.ins import cards
    from projectzero.ins.views_cards import _get_card

    assert connection.settings_dict["NAME"] == "projectzero_load"
    plan = json.loads(Path("/tmp/load.json").read_text())["dashboard"]
    result = json.loads(Path("/results/dashboard.json").read_text())
    saved = {c["name"]: c["id"] for c in plan["cards"]}
    people = {v["role"]: UUID(v["user"]) for v in plan["viewers"]}
    # Inspect the slowest nonempty path per card and include the numeric field sum.
    ranked = sorted(
        (
            (stats["p95_ms"] or 0, name, role)
            for mode in ("loaded", "alone")
            for role, group in result[mode].items()
            for name, stats in group["cards"].items()
            if group["first_counts"].get(name, 0)
        ),
        reverse=True,
    )
    selected = {}
    for latency, name, role in ranked:
        if len(selected) < 3 or name == "total-estimate":
            selected.setdefault(name, (latency, role))

    for name, (latency, role) in selected.items():
        viewer = people[role]
        board, card = _get_card(viewer, UUID(plan["id"]), UUID(saved[name]))
        queries = []

        def capture(execute, sql, params, many, context, collected=queries):
            # A total with a scalar subquery can use positional columns in the outer SELECT.
            if (
                not many
                and sql.startswith("SELECT ")
                and (
                    'AS "_v0"' in sql
                    or 'AS "_m0"' in sql
                    or sql.startswith('SELECT COUNT("__col')
                )
            ):
                collected.append((sql, params))
            return execute(sql, params, many, context)

        with connection.execute_wrapper(capture):
            computed = cards.compute(card.kind, card.spec, viewer, board.filters, {})
        if computed.get("error") or not queries:
            raise RuntimeError(f"No successful aggregate from {name}.")
        print(f"{name}, {role}, observed p95 {latency} ms")
        reports = []
        with connection.cursor() as cursor:
            for sql, params in queries:
                cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params)
                reports.append("\n".join(line for (line,) in cursor.fetchall()))
                print(reports[-1])
        # Small fixtures often use a sequential scan. Check the real seeded sum rather than forcing a planner setting.
        if (
            name == "total-estimate"
            and result["size"]["items"] >= 100_000
            and not any("pz_value_by_item_number" in entry for entry in reports)
        ):
            raise AssertionError("The numeric sum missed the covering index.")


if __name__ == "__main__":
    main()
