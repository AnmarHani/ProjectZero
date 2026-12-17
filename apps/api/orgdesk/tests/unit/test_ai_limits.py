# SPDX-License-Identifier: AGPL-3.0-only

from datetime import datetime

import pytest

from orgdesk.ai import config, limits
from orgdesk.core.errors import OdError

pytestmark = pytest.mark.fr("FR-31")


@pytest.fixture(autouse=True)
def two_an_hour(monkeypatch):
    monkeypatch.setattr(config, "get", lambda: {"per_person_hourly": 2})
    limits._valkey().delete("od:ai:hour:sara", "od:ai:hour:omar")


def test_the_limit_is_for_each_person_and_says_when_it_ends():
    limits.check_hourly("sara")
    limits.check_hourly("sara")
    with pytest.raises(OdError) as error:
        limits.check_hourly("sara")
    assert (error.value.code, error.value.status, error.value.details["minutes"]) == ("ai_limit_reached", 429, 60)
    left = datetime.fromisoformat(error.value.details["until"]).timestamp() - datetime.now().timestamp()
    assert 3590 < left <= 3600
    limits.check_hourly("omar")


def test_an_hour_later_there_is_room_again(monkeypatch):
    monkeypatch.setattr(limits, "HOUR", 0)
    for _ in range(5):
        limits.check_hourly("sara")


def test_after_the_limit_was_lowered_the_wait_is_for_the_run_that_makes_room(monkeypatch):
    monkeypatch.setattr(config, "get", lambda: {"per_person_hourly": 3})
    for _ in range(3):
        limits.check_hourly("sara")
    runs = limits._valkey().zrange("od:ai:hour:sara", 0, -1, withscores=True)
    monkeypatch.setattr(config, "get", lambda: {"per_person_hourly": 1})
    with pytest.raises(OdError) as error:
        limits.check_hourly("sara")
    until = datetime.fromisoformat(error.value.details["until"]).timestamp()
    assert until == int(runs[2][1] + limits.HOUR)
