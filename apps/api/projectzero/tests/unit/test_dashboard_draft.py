# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json
from contextlib import asynccontextmanager

import pytest

from projectzero.ai import budget, client, limits
from projectzero.core.errors import PzError
from projectzero.ins import compile, draft, draft_schema

pytestmark = [pytest.mark.unit, pytest.mark.feature("dashboards", "ai_connections")]

SETTINGS = {"context_tokens": 4096, "extra_instructions": "Keep titles short.", "parallel": 2}
REQUESTS = {
    "projects": {},
    "departments": {"it": "IT"},
    "request_types": {"laptop": {"name": "Laptop", "department": "it"}},
    "sources": {"requests": {}},
    "custom_fields": {"requests": {}},
    "scope": {"department_id": "it"},
}


def test_department_scope_stays_a_positive_condition():
    conditions = {"type": "laptop", "status__in": "open,in_progress"}
    assert draft_schema._filters("requests", conditions, REQUESTS) == {
        "and": [{"department": "it"}, {"type": "laptop"}, {"status__in": "open,in_progress"}]
    }


@pytest.mark.parametrize(
    "filters",
    [
        {"department__in": "it,other"},
        {"type": "other"},
        {"or": [{"department": "it"}, {"department": "other"}]},
        {"project_id": "other"},
    ],
)
def test_invisible_or_incompatible_filters_are_never_dropped_silently(filters):
    with pytest.raises(compile.CardProblem):
        draft_schema._filters("requests", filters, REQUESTS)


def test_long_catalogue_keeps_whole_entries_and_the_selected_place():
    fields = {f"customproperty_{i}": {"name": "السعر", "type": "money"} for i in range(500)}
    schema = REQUESTS | {"custom_fields": {"requests": fields}}
    messages, tokens = draft._messages(SETTINGS, "ar", "قيمة الطلبات", "dashboard", schema)
    payload = json.loads(messages[1]["content"])
    assert 0 < len(payload["custom_fields"]["requests"]) < 500
    assert payload["prompt"] == "قيمة الطلبات" and payload["scope"] == REQUESTS["scope"]
    assert sum(budget.estimate(m["content"]) for m in messages) + tokens <= SETTINGS["context_tokens"]


@pytest.fixture
def model(monkeypatch):
    calls = []
    replies = []

    async def wait(user, parallel):
        yield 1

    @asynccontextmanager
    async def held(user):
        calls.append("held")
        try:
            yield
        finally:
            calls.append("released")

    async def stream(messages, max_tokens, *, schema, settings):
        assert settings is SETTINGS and schema is draft.FORM
        assert SETTINGS["extra_instructions"] in messages[0]["content"]
        calls.append(json.loads(messages[1]["content"])["mode"])
        yield replies.pop(0)

    monkeypatch.setattr(draft_schema, "visible", lambda *args: REQUESTS | {"scope": {}})
    monkeypatch.setattr(limits, "check_hourly", lambda user: calls.append("counted"))
    monkeypatch.setattr(limits, "wait_for_place", wait)
    monkeypatch.setattr(limits, "held", held)
    monkeypatch.setattr(client, "stream", stream)
    return calls, replies


def test_one_retry_in_one_slot_then_at_most_eight_valid_widgets(model):
    calls, replies = model
    widget = {"title": "Items", "kind": "number", "spec": {"source": "requests", "measures": [{"fn": "count"}]}}
    # No filters so compilation builds expressions only.
    replies.extend(["{", json.dumps({"title": "Review", "widgets": [widget] * 16})])
    result = draft.generate(None, "en", SETTINGS, prompt="Count requests", mode="dashboard")
    assert calls == ["counted", "held", "dashboard", "dashboard", "released"]
    assert len(result["widgets"]) == 8 and result["warnings"]


def test_provider_that_ignores_the_size_limit_is_stopped(model):
    calls, replies = model
    replies.append("x" * (draft.MAX_ANSWER + 1))
    with pytest.raises(PzError, match="ai_unreadable"):
        draft.generate(None, "en", SETTINGS, prompt="Count requests", mode="widget")
    assert calls == ["counted", "held", "widget", "released"]
