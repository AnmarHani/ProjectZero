# SPDX-License-Identifier: AGPL-3.0-only

from datetime import datetime

import pytest

from projectzero.ai import config, limits
from projectzero.core.errors import PzError

pytestmark = pytest.mark.feature("ai_connections")


def forget():
    limits._valkey().delete("pz:ai:hour:sara", "pz:ai:hour:omar", limits.ORGANIZATION)


@pytest.fixture
def allow(monkeypatch):
    def run(person, organization=0):
        both = {"per_person_hourly": person, "organization_daily": organization}
        monkeypatch.setattr(config, "get", lambda: both)

    return run


@pytest.fixture(autouse=True)
def two_an_hour(allow):
    allow(2)
    forget()
    yield
    forget()


def refusal(person):
    with pytest.raises(PzError) as error:
        limits.check_hourly(person)
    assert error.value.status == 429
    return error.value


def test_the_limit_is_for_each_person_and_says_when_it_ends():
    limits.check_hourly("sara")
    limits.check_hourly("sara")
    with pytest.raises(PzError) as error:
        limits.check_hourly("sara")
    assert (error.value.code, error.value.status, error.value.details["minutes"]) == ("ai_limit_reached", 429, 60)
    left = datetime.fromisoformat(error.value.details["until"]).timestamp() - datetime.now().timestamp()
    assert 3590 < left <= 3600
    limits.check_hourly("omar")


def test_an_hour_later_there_is_room_again(monkeypatch):
    monkeypatch.setattr(limits, "HOUR", 0)
    for _ in range(5):
        limits.check_hourly("sara")


def test_after_the_limit_was_lowered_the_wait_is_for_the_run_that_makes_room(allow):
    allow(3)
    for _ in range(3):
        limits.check_hourly("sara")
    runs = limits._valkey().zrange("pz:ai:hour:sara", 0, -1, withscores=True)
    allow(1)
    with pytest.raises(PzError) as error:
        limits.check_hourly("sara")
    until = datetime.fromisoformat(error.value.details["until"]).timestamp()
    assert until == int(runs[2][1] + limits.HOUR)


def test_the_limit_of_the_organization_is_for_everybody_together(allow):
    allow(2, organization=3)
    limits.check_hourly("sara")
    limits.check_hourly("sara")
    limits.check_hourly("omar")
    error = refusal("omar")
    assert (error.code, error.details["minutes"], error.details["hours"]) == ("ai_organization_limit_reached", 1440, 24)
    with pytest.raises(PzError, match="ai_organization_limit_reached"):
        limits.check_hourly("omar", count=False)
    assert (limits.used_today(), limits.left_this_hour("omar")) == (3, 0)


def test_what_one_limit_refuses_does_not_count_for_the_other(allow):
    allow(1, organization=3)
    limits.check_hourly("sara")
    for _ in range(3):
        assert refusal("sara").code == "ai_limit_reached"
    assert limits.used_today() == 1

    allow(5, organization=1)
    for _ in range(3):
        assert refusal("omar").code == "ai_organization_limit_reached"
    allow(5)
    assert limits.left_this_hour("omar") == 5


def test_a_look_does_not_count():
    limits.check_hourly("sara", count=False)
    assert (limits.used_today(), limits.left_this_hour("sara")) == (0, 2)


def test_unlimited(allow):
    allow(0)
    for _ in range(5):
        limits.check_hourly("sara")
    assert limits.left_this_hour("sara") is None
    assert limits.used_today() == 5, "it is counted all the same, for the settings page"

    allow(0, organization=6)
    assert limits.left_this_hour("sara") == 1
    allow(2, organization=6)
    assert (limits.left_this_hour("sara"), limits.left_this_hour("omar")) == (0, 1), "the smaller of the two"


def test_a_day_later_there_is_room_again(allow, monkeypatch):
    allow(0, organization=1)
    monkeypatch.setattr(limits, "DAY", 0)
    for _ in range(3):
        limits.check_hourly("sara")
