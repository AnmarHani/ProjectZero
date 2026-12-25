# SPDX-License-Identifier: AGPL-3.0-only

"""Relative dates in the organization's time zone and `@me` / `@my_department`."""

from datetime import UTC, date, datetime
from unittest.mock import patch

import pytest

from projectzero.core.models import OrgSettings
from projectzero.items.query import dynamic
from projectzero.org import changes, departments
from projectzero.org.models import Department

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("views")]


def _at(when, tz="Asia/Riyadh"):
    settings = OrgSettings.get()
    settings.timezone = tz
    settings.save(update_fields=["timezone"])
    return patch("projectzero.items.query.dynamic.timezone.localdate", return_value=when)


class TestRelativeDays:
    def test_simple_words(self):
        with _at(date(2026, 1, 1)):
            assert dynamic.days("today") == (date(2026, 1, 1), date(2026, 1, 1))
            assert dynamic.days("yesterday") == (date(2025, 12, 31), date(2025, 12, 31))
            assert dynamic.days("tomorrow") == (date(2026, 1, 2), date(2026, 1, 2))
            assert dynamic.days("before_today") == (None, date(2025, 12, 31))
            assert dynamic.days("after_today") == (date(2026, 1, 2), None)

    def test_spans_and_month_clamping(self):
        with _at(date(2026, 3, 31)):
            assert dynamic.days("past:1:m") == (date(2026, 2, 28), date(2026, 3, 31))
            assert dynamic.days("next:7:d") == (date(2026, 3, 31), date(2026, 4, 7))
            assert dynamic.days("past:2:w") == (date(2026, 3, 17), date(2026, 3, 31))
            assert dynamic.days("next:1:m") == (date(2026, 3, 31), date(2026, 4, 30))

    @pytest.mark.parametrize("today", [date(2026, 1, 1), date(2026, 1, 31)])
    def test_this_month_quarter_and_year(self, today):
        with _at(today):
            assert dynamic.days("this:m") == (date(2026, 1, 1), date(2026, 1, 31))
            assert dynamic.days("this:q") == (date(2026, 1, 1), date(2026, 3, 31))
            assert dynamic.days("this:y") == (date(2026, 1, 1), date(2026, 12, 31))

    @pytest.mark.parametrize("bad", ["", "this:d", "past:0:d", "past:1000:d", "next:-1:d", "soon", None, 42])
    def test_invalid_words_raise(self, bad):
        with _at(date(2026, 1, 1)):
            with pytest.raises(ValueError):
                dynamic.days(bad)

    def test_within_instants_uses_org_timezone(self):
        settings = OrgSettings.get()
        settings.timezone = "Asia/Riyadh"
        settings.save(update_fields=["timezone"])
        q = dynamic.within("created_at", date(2026, 1, 1), date(2026, 1, 1), instants=True)
        bounds = dict(q.children)
        # 2026-01-01 00:00 +03:00 is 2025-12-31 21:00 UTC; 22:30 UTC on Dec 31 falls inside Jan 1 in Riyadh.
        moment = datetime(2025, 12, 31, 22, 30, tzinfo=UTC)
        assert bounds["created_at__gte"] <= moment < bounds["created_at__lt"]

        prev = dict(dynamic.within("created_at", date(2025, 12, 31), date(2025, 12, 31), instants=True).children)
        assert not (prev["created_at__gte"] <= moment < prev["created_at__lt"])


class TestDynamicPeople:
    def test_me_and_my_department_across_two_departments_and_deactivated_member(self, make_user):
        sara = make_user("sara@example.com")
        omar = make_user("omar@example.com")
        lina = make_user("lina@example.com")
        gone = make_user("gone@example.com", is_active=False)
        loner = make_user("loner@example.com")

        with changes.change(sara, "test") as ch:
            it = Department.objects.create(name_en="IT", code="IT")
            ops = Department.objects.create(name_en="Ops", code="OPS")
            departments.add_member(ch, it, sara)
            departments.add_member(ch, it, omar)
            departments.add_member(ch, it, gone)
            departments.add_member(ch, ops, sara)
            departments.add_member(ch, ops, lina)

        assert set(dynamic.people(["@me"], sara.id)) == {sara.id}
        assert set(dynamic.people(["@my_department"], sara.id)) == {sara.id, omar.id, lina.id}
        assert gone.id not in dynamic.people(["@my_department"], sara.id)
        assert dynamic.people(["@my_department"], loner.id) == []
