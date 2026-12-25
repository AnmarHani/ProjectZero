# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import UTC, datetime, timedelta

import pytest

from projectzero.core.calendar import working_minutes_between
from projectzero.core.calendar_models import Calendar, Holiday
from projectzero.req import chain, hand_over

pytestmark = [pytest.mark.unit, pytest.mark.feature("approvals")]


@pytest.mark.django_db
def test_working_time_skips_the_weekend_and_holidays():
    day = [["09:00", "12:00"], ["13:00", "18:00"]]
    calendar = Calendar.objects.create(name_en="IT", timezone="Asia/Riyadh", week=[day] * 4 + [[], [], day])
    start = datetime(2026, 12, 17, 12, tzinfo=UTC)  # Thursday, 15:00 in Riyadh
    reminder, due = hand_over.deadlines(start, 480, calendar)
    assert reminder == datetime(2026, 12, 20, 7, tzinfo=UTC)
    assert due == datetime(2026, 12, 20, 12, tzinfo=UTC)
    Holiday.objects.create(calendar=calendar, on_date=due.date(), name_en="Holiday")
    assert hand_over.deadlines(start, 480, calendar) == (reminder + timedelta(days=1), due + timedelta(days=1))
    assert working_minutes_between(start, due, calendar) == 180


def test_without_a_calendar_count_elapsed_time():
    start = datetime(2026, 12, 17, 12, tzinfo=UTC)
    assert hand_over.deadlines(start, 1, None) == (start + timedelta(seconds=30), start + timedelta(minutes=1))


def test_old_versions_are_read_without_ever_turning_on_hand_over():
    original = {"remind_after": 100, "escalate_after": 480}
    assert chain.normalized(original) == {"target": {"minutes": 480}, "hand_over": False, "alternative": []}
    assert original == {"remind_after": 100, "escalate_after": 480}
