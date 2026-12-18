# SPDX-License-Identifier: AGPL-3.0-only

"""The organization's working days and holidays (TK-250, FR-24.20, design 11.14)."""

import json
from datetime import date

import pytest
from django.test import Client

from orgdesk.core import calendar
from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.calendar_models import Calendar, Holiday
from orgdesk.core.models import OrgSettings
from orgdesk.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-24.20")]

ADDRESS = "/api/od/settings/working-days/"
EID = {"on": "2027-03-10", "name": {"en": "Eid al-Fitr", "ar": "عيد الفطر"}}


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com")


@pytest.fixture
def client(sara):
    client = Client()
    client.force_login(sara)
    return client


@pytest.fixture
def put(client):
    return lambda **values: client.put(ADDRESS, json.dumps(values), "application/json")


@pytest.fixture
def allowed(sara):
    give(sara, ["org.settings.manage"], ORG)


def body(**changes):
    return {"week_starts": 6, "working_days": [6, 0, 1, 2, 3], "holidays": [], **changes}


def test_the_start_values_are_sunday_to_thursday_and_not_yet_confirmed(client):
    answer = client.get(ADDRESS)
    assert answer.status_code == 200
    assert answer.json() == {"week_starts": 6, "working_days": [0, 1, 2, 3, 6], "holidays": [], "confirmed": False}
    made = Calendar.objects.get()
    assert made.week[4] == [] and made.week[6] == [["09:00", "17:00"]]
    assert OrgSettings.get().default_calendar_id == made.id
    client.get(ADDRESS)
    assert Calendar.objects.count() == 1


def test_an_admin_changes_and_confirms_them(put, client, allowed, sara):
    client.get(ADDRESS)
    answer = put(**body(week_starts=0, working_days=[0, 1, 2, 3, 4], holidays=[EID]))
    assert answer.status_code == 200
    assert answer.json() == {
        "week_starts": 0,
        "working_days": [0, 1, 2, 3, 4],
        "holidays": [EID],
        "confirmed": True,
    }
    assert client.get(ADDRESS).json() == answer.json()
    entry = AuditEntry.objects.get(action="settings.working_days")
    assert entry.before == {"week_starts": 6, "working_days": [0, 1, 2, 3, 6], "holidays": []}
    assert entry.after == {"week_starts": 0, "working_days": [0, 1, 2, 3, 4], "holidays": ["2027-03-10"]}
    assert entry.actor_id == sara.id


def test_saving_the_same_days_confirms_them_without_an_audit_entry(put, allowed):
    assert put(**body()).json()["confirmed"] is True
    assert not AuditEntry.objects.filter(action="settings.working_days").exists()


def test_holidays_are_replaced_and_renamed_in_place(put, allowed):
    put(**body(holidays=[EID, {"on": "2027-09-23", "name": {"en": "National Day"}}]))
    kept = Holiday.objects.get(on_date=date(2027, 3, 10))
    answer = put(**body(holidays=[{"on": "2027-03-10", "name": {"en": "  Eid  al-Fitr ", "ar": "العيد"}}]))
    assert answer.json()["holidays"] == [{"on": "2027-03-10", "name": {"en": "Eid al-Fitr", "ar": "العيد"}}]
    assert list(Holiday.objects.values_list("id", flat=True)) == [kept.id]


def test_the_hours_of_a_day_that_stays_a_working_day_are_kept(put, allowed):
    made = calendar.org_calendar()
    made.week[0] = [["08:00", "12:00"], ["13:00", "16:00"]]
    made.save()
    put(**body(working_days=[0, 1]))
    made.refresh_from_db()
    assert made.week[0] == [["08:00", "12:00"], ["13:00", "16:00"]]
    assert made.week[1] == [["09:00", "17:00"]]
    assert made.week[2:] == [[]] * 5


def test_the_working_week_counts_what_was_saved(put, allowed):
    put(**body(holidays=[{"on": "2026-12-21", "name": {"ar": "عطلة"}}]))
    week = calendar.working_week()
    assert week.week_starts == 6
    assert week.workdays == {6, 0, 1, 2, 3}
    assert not week.is_working_day(date(2026, 12, 21))
    assert not week.is_working_day(date(2026, 12, 25))
    assert week.is_working_day(date(2026, 12, 20))


def test_reading_needs_only_a_sign_in_and_changing_needs_the_right(client, put):
    assert client.get(ADDRESS).status_code == 200
    assert put(**body()).status_code == 403
    assert Client().get(ADDRESS).status_code in (401, 403)


@pytest.mark.parametrize(
    ("change", "code", "where"),
    [
        ({"working_days": []}, "no_working_days", None),
        ({"holidays": [EID, EID]}, "holiday_twice", 1),
        ({"holidays": [{"on": "2027-03-10", "name": {"en": " ", "ar": ""}}]}, "holiday_needs_name", 0),
        ({"holidays": [{"on": "1999-12-31", "name": {"en": "Old"}}]}, "holiday_outside_years", 0),
        ({"holidays": [{"on": "2027-03-10", "name": {"en": "x" * 101}}]}, "holiday_name_too_long", 0),
        (
            {"holidays": [{"on": f"2027-01-{n % 28 + 1:02d}", "name": {"en": "x"}} for n in range(401)]},
            "too_many_holidays",
            None,
        ),
    ],
)
def test_what_is_refused_says_what_to_do(put, allowed, change, code, where):
    answer = put(**body(**change))
    assert answer.status_code == 422
    assert answer.json()["code"] == code
    assert "{" not in answer.json()["message"]
    if where is not None:
        assert answer.json()["details"]["position"] == where
    assert not Holiday.objects.exists()


@pytest.mark.parametrize(
    "wrong",
    [{"week_starts": 7}, {"working_days": [7]}, {"working_days": "sunday"}, {"holidays": [{"on": "2027-02-30"}]}],
)
def test_malformed_values_are_refused_by_field(put, allowed, wrong):
    answer = put(**body(**wrong))
    assert answer.status_code == 422
    assert list(answer.json()["details"]["fields"]) == list(wrong)


def test_an_arabic_reader_gets_the_refusal_in_arabic(put, allowed, sara):
    from plane.db.models import Profile

    Profile.objects.filter(user=sara).update(language="ar")
    answer = put(**body(working_days=[]))
    assert "يوم عمل" in answer.json()["message"]
