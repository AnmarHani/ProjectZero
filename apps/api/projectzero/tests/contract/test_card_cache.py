# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Only the current reader can reuse a computed total, and only while the card and filters match."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone

from projectzero.ins import cards
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.tests.contract.test_card_data import org  # noqa: F401
from projectzero.tests.give import give, take
from projectzero.tests.tokens import program
from plane.db.models import Issue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("speed", "security", "dashboards")]


@pytest.fixture
def saved(org, settings):  # noqa: F811
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    owner = org.call["Sara"]
    board = owner("POST", "dashboards/", {"name": {"en": "Scoped numbers"}}).json()
    path = f"dashboards/{board['id']}/"
    audience = [{"kind": "person", "id": str(reader.id)} for reader in (org.huda, org.dana, org.omar)]
    assert owner("PATCH", path, {"sharing": {"view": audience, "edit": []}}).status_code == 200
    spec = {"source": "work_items", "measures": [{"fn": "count"}]}
    card = owner(
        "POST",
        path + "cards/",
        {
            "kind": "number",
            "title": "Count",
            "layout": {"x": 0, "y": 0, "w": 4, "h": 3},
            "spec": spec,
        },
    ).json()
    url = path + f"cards/{card['id']}/data/"

    def load(who="Sara", filters=None, refresh=False):
        reply = org.call[who]("POST", url, {"filters": filters or {}, "refresh": refresh})
        assert reply.status_code == 200, reply.content
        return reply.json()

    return board["id"], card["id"], url, load


def test_alternating_readers_and_removing_the_dashboard_share(org, saved):  # noqa: F811
    board, _, url, load = saved
    with patch.object(cards, "compute", wraps=cards.compute) as compute:
        first = load()
        for _ in range(20):
            assert load("Huda")["total"]["count"] == 6
            assert load() == first
        assert first["total"]["count"] == 3
        assert compute.call_count == 2
    Dashboard.objects.filter(pk=board).update(view_audience=None)
    assert org.call["Huda"]("POST", url, {"filters": {}}).status_code == 404


def test_refresh_skips_and_replaces_the_cached_result_and_expiry_includes_query_time(org, saved, monkeypatch):  # noqa: F811
    _, _, _, load = saved
    initial = load()
    Issue.objects.create(project=org.proj_a, state=org.state_a, name="After the first request")
    assert load() == initial
    fresh = load(refresh=True)
    assert fresh["computed_at"] != initial["computed_at"]
    assert fresh["total"]["count"] == 4 and load() == fresh
    grant = give(org.dana, "editor", {"project": org.proj_a.id})
    assert load("Dana")["total"]["count"] == 4
    take(grant)
    assert load("Dana", refresh=True)["total"]["count"] == 0
    assert load("Dana")["total"]["count"] == 0
    grant = give(org.sara, "editor", {"project": org.proj_b.id})
    assert load(refresh=True)["total"]["count"] == 7
    take(grant)
    later = timezone.now() + timedelta(seconds=31)
    monkeypatch.setattr(timezone, "now", lambda: later)
    assert load()["total"]["count"] == 4


def test_all_three_filters_card_version_and_spec_are_part_of_the_lookup(saved):
    board, identity, _, load = saved
    assert load()["total"]["count"] == 3
    assert load(filters={"priority": "high"})["total"]["count"] == 2
    widgets = Card.objects.filter(pk=identity)
    base = widgets.get().spec
    widgets.update(spec=base | {"filters": {"priority": "low"}})
    assert load()["total"]["count"] == 1
    Dashboard.objects.filter(pk=board).update(filters={"priority": "high"})
    assert load()["total"]["count"] == 0
    widgets.update(spec=base)
    assert load()["total"]["count"] == 2
    widgets.update(version=widgets.get().version + 1)
    with patch.object(cards, "compute", wraps=cards.compute) as compute:
        assert load()["total"]["count"] == 2
        assert compute.call_count == 1


def test_limited_field_never_reuses_another_readers_value_or_an_error(org, saved):  # noqa: F811
    _, identity, _, load = saved
    spec = {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{org.salary.id}"}]}
    Card.objects.filter(pk=identity).update(spec=spec)
    assert load()["total"]["values"] == ["2200"]
    with patch.object(cards, "compute", wraps=cards.compute) as compute:
        for _ in range(2):
            assert load("Omar")["error"]["code"] == "field_unavailable"
        assert compute.call_count == 2


@pytest.mark.feature("access")
def test_a_token_neither_takes_nor_leaves_a_total(org, saved):  # noqa: F811
    board, identity, _, load = saved
    path = f"dashboards/{board}/cards/{identity}/data/"
    call = program(org.sara, {"dashboards": "read", "work": "read"})

    def with_token():
        return call("POST", path, {"filters": {}}).json()["total"]["count"]

    assert with_token() == 3
    Issue.objects.create(project=org.proj_a, state=org.state_a, name="After the first call")
    assert load()["total"]["count"] == 4
    Issue.objects.create(project=org.proj_a, state=org.state_a, name="After the second call")
    assert (load()["total"]["count"], with_token(), load()["total"]["count"]) == (4, 5, 4)
