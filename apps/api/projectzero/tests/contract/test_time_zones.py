# SPDX-License-Identifier: AGPL-3.0-only

"""Which day it is for whom. A person's today is the day in their own time zone; who never chose one has the
organization's."""

import importlib
from datetime import UTC, date, datetime

import pytest
from django.apps import apps
from django.test import Client
from django.utils import timezone

from projectzero.ai import dates
from projectzero.ai.assistant import sight
from projectzero.core import org_settings, zones
from projectzero.core.models import OrgSettings
from projectzero.items import personal
from projectzero.org import changes
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Issue, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("personal_tasks")]

migration = importlib.import_module("projectzero.core.migrations.0008_time_zone_of_people")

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


@pytest.mark.parametrize("chosen", ["UTC", "Europe/Berlin"])
def test_confirming_a_profile_zone_keeps_it_even_when_the_organization_matches(workspace, make_user, chosen):
    admin = make_user("huda@example.com")
    reader = make_user("reader@example.com")
    client = Client()
    client.force_login(reader)
    response = client.patch("/api/users/me/", {"user_timezone": chosen}, content_type="application/json")
    assert response.status_code == 200 and zone_of(reader) == chosen
    org_settings.update(admin, {"timezone": chosen})
    org_settings.update(admin, {"timezone": "Asia/Riyadh"})
    assert (zone_of(reader), zone_of(admin)) == (chosen, "Asia/Riyadh")


def test_unrelated_or_invalid_profile_edits_keep_the_organization_default(workspace, make_user):
    admin = make_user("huda@example.com")
    reader = make_user("reader@example.com")
    client = Client()
    client.force_login(reader)
    url = "/api/users/me/"
    assert client.patch(url, {"first_name": "Reader"}, content_type="application/json").status_code == 200
    assert client.patch(url, {"user_timezone": "Mars/Olympus"}, content_type="application/json").status_code == 400
    org_settings.update(admin, {"timezone": "Asia/Riyadh"})
    assert zone_of(reader) == "Asia/Riyadh"


def test_upgrade_preserves_existing_zones_that_differ_from_the_default(make_user):
    from django.db import connection

    migration = importlib.import_module("projectzero.org.migrations.0018_timezone_choices")
    admin = make_user("huda@example.com")
    reader = make_user("reader@example.com", user_timezone="Europe/Berlin")
    # The live models used by this fixture guard writes that historical Django models allow.
    with changes.automatic():
        migration.preserve_distinct_zones(apps, connection.schema_editor())
    org_settings.update(admin, {"timezone": "Europe/Berlin"})
    org_settings.update(admin, {"timezone": "Asia/Riyadh"})
    assert (zone_of(reader), zone_of(admin)) == ("Europe/Berlin", "Asia/Riyadh")
