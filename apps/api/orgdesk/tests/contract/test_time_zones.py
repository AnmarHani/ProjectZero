# SPDX-License-Identifier: AGPL-3.0-only

"""Which day it is for whom (TK-405). A person's today is the day in their own time zone; who never chose one has the
organization's."""

import importlib
from datetime import UTC, date, datetime

import pytest
from django.apps import apps
from django.utils import timezone

from orgdesk.ai import dates
from orgdesk.ai.assistant import sight
from orgdesk.core import org_settings, zones
from orgdesk.core.models import OrgSettings
from orgdesk.items import personal
from orgdesk.tests.office import office  # noqa: F401
from plane.db.models import Issue, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-29.4")]

migration = importlib.import_module("orgdesk.core.migrations.0007_time_zone_of_people")

# 22:00 in UTC, when it is already 01:00 on the next day in Riyadh.
LATE_EVENING = datetime(2026, 12, 17, 22, 0, tzinfo=UTC)
THURSDAY, FRIDAY = date(2026, 12, 17), date(2026, 12, 18)


@pytest.fixture
def clock(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: LATE_EVENING)


def organization_in(name):
    OrgSettings.get()
    OrgSettings.objects.update(timezone=name)


def zone_of(user):
    return User.objects.get(id=user.id).user_timezone


def test_a_persons_day_is_the_day_where_they_are(clock, make_user):
    sara = make_user("sara@example.com", user_timezone="Asia/Riyadh")
    lina = make_user("lina@example.com")
    assert dates.today(sara) == personal.today(sara) == FRIDAY
    assert dates.today(lina) == dates.today() == THURSDAY, "Lina and the organization are on UTC"
    organization_in("Asia/Riyadh")
    assert dates.today() == FRIDAY, "a job about nobody goes by the organization"


def test_a_name_that_is_no_time_zone_is_the_organizations(make_user):
    organization_in("Asia/Riyadh")
    sara = make_user("sara@example.com", user_timezone="Mars/Olympus")
    assert zones.of(sara) == zones.of() == zones.organization()
    assert str(zones.of(sara)) == "Asia/Riyadh"


def test_late_means_late_on_the_persons_own_day(clock, office):  # noqa: F811
    """The summary counts and marks the same items late as the lists Sara looks at."""
    sara, lina, web = office.sara, office.lina, office.web
    User.objects.filter(id=sara.id).update(user_timezone="Asia/Riyadh")
    sara.refresh_from_db()
    Issue.objects.create(name="Due Thursday", project=web, state=web.states["backlog"], target_date=THURSDAY)
    Issue.objects.create(name="Due Friday", project=web, state=web.states["backlog"], target_date=FRIDAY)
    hers, his = sight.place(sara, "project", web.id), sight.place(lina, "project", web.id)
    assert hers.counts["late"] == 1 and his.counts["late"] == 0
    assert sorted(late for _, _, late in hers.items) == [False, True]


def test_people_left_on_utc_get_the_organizations_time_zone(make_user):
    organization_in("Asia/Riyadh")
    left = make_user("sara@example.com")
    chose = make_user("lina@example.com", user_timezone="Europe/Berlin")
    bot = make_user("bot@example.com", is_bot=True)
    migration.forwards(apps, None)
    assert (zone_of(left), zone_of(chose), zone_of(bot)) == ("Asia/Riyadh", "Europe/Berlin", "UTC")


def test_an_organization_on_utc_moves_nobody(make_user):
    organization_in("UTC")
    sara = make_user("sara@example.com")
    migration.forwards(apps, None)
    assert zone_of(sara) == "UTC"


def test_when_the_organization_moves_its_people_move_with_it(make_user):
    admin = make_user("huda@example.com")
    lina = make_user("lina@example.com", user_timezone="Europe/Berlin")
    org_settings.update(admin, {"timezone": "Asia/Riyadh"})
    assert (zone_of(admin), zone_of(lina)) == ("Asia/Riyadh", "Europe/Berlin")
    org_settings.update(admin, {"timezone": "Asia/Dubai"})
    assert (zone_of(admin), zone_of(lina)) == ("Asia/Dubai", "Europe/Berlin")
    org_settings.update(admin, {"currency": "SAR"})
    assert zone_of(admin) == "Asia/Dubai"
