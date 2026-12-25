# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The timing harness must never count a card-level refusal as a successful response."""

import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.feature("speed")]


@pytest.fixture
def harness(monkeypatch):
    repo = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).resolve().parents[5])
    monkeypatch.syspath_prepend(str(repo / "scripts/projectzero"))
    import dashboard_replay

    return dashboard_replay


def board(harness):
    return {
        "id": str(uuid4()),
        "cards": [
            {"kind": kind, "name": f"card-{index}", "id": str(uuid4())}
            for index, kind in enumerate(harness.KINDS.elements())
        ],
        "viewers": [{"role": role, "user": str(uuid4())} for role in harness.ROLES],
    }


def test_distinct_viewers_and_synthetic_scope_only(harness):
    url = "http://127.0.0.1:8765"
    synthetic = board(harness)
    background = {"projects": [{"items": ["a"]}], "user": str(uuid4())}
    plan = {"synthetic": True, "slug": "projectzero-load", "sessions": [background], "dashboard": synthetic}
    assert harness.validate(plan, url, 1) == synthetic
    with pytest.raises(ValueError):
        harness.validate(plan, "https://example.org", 1)
    synthetic["viewers"][0]["user"] = background["user"]
    with pytest.raises(ValueError):
        harness.validate(plan, url, 1)
    synthetic["viewers"][0]["user"] = str(uuid4())
    synthetic["cards"].pop()
    with pytest.raises(ValueError):
        harness.validate(plan, url, 1)


def test_slowest_completion_and_invalid_round(harness, monkeypatch):
    fixture = board(harness)
    slow = fixture["cards"][0]["id"]
    failed = False

    forced = []

    def reply(base, path, kind, headers, barrier, refresh):
        forced.append(refresh)
        barrier.wait(timeout=2)
        if slow in path:
            return (1.0, 4.25, "card_too_slow" if failed else None, 0)
        return (0.5, 1.25, None, 5)

    monkeypatch.setattr(harness, "fetch", reply)
    settings = SimpleNamespace(rounds=2, base="unused")

    def run():
        return harness.rounds(settings, fixture, {"member": {}})["member"]

    complete = run()
    assert forced == [True] * 12 + [False] * 12
    assert complete["refresh_ms"] == 3750
    assert complete["p95_ms"] == 3750 and not complete["within_limit"]
    assert complete["cards"]["card-0"]["median_ms"] == 3250
    failed = True
    refused = run()
    assert refused["samples"] == 0 and refused["p95_ms"] is None and not refused["within_limit"]
    assert refused["errors"] == {"card-0": {"card_too_slow": 2}}
