# SPDX-License-Identifier: AGPL-3.0-only

"""When people are away, who sets it and who learns of it."""

import uuid
from datetime import date, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.test import Client

from projectzero.core import zones
from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, leave, people
from projectzero.org.models import Leave
from projectzero.tests.desk import caller, come_back, desk, go_on_leave, refusal  # noqa: F401
from projectzero.tests.give import ORG, give
from plane.db.models import Notification, User

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("people")]


def day(n):
    return str(zones.today() + timedelta(days=n))


def dates(first, last, stand_in=None):
    return {"starts_on": day(first), "ends_on": day(last), "stand_in": stand_in and str(stand_in.id)}


def named(user):
    return {"id": str(user.id), "display_name": user.display_name}


@pytest.fixture
def huda(make_user):
    """An org admin."""
    user = make_user("huda@example.com", display_name="Huda")
    give(user, "admin", ORG)
    return user


@pytest.mark.feature("access")
def test_a_person_sets_it_and_ends_it(desk):  # noqa: F811
    call = caller(desk.sara)
    assert call("GET", "me/leave/").json() == {"leave": None}
    kept = call("PUT", "me/leave/", dates(0, 4, desk.omar)).json()["leave"]
    both = {"stand_in": named(desk.omar), "decides": named(desk.omar)}
    assert kept == {"starts_on": day(0), "ends_on": day(4), "now": True, **both}
    assert call("GET", "me/leave/").json()["leave"] == kept
    [entry] = AuditEntry.objects.filter(action="person.leave_set")
    assert (entry.actor_id, entry.target_id, entry.before) == (desk.sara.id, str(desk.sara.id), None)
    assert entry.after == {"starts_on": day(0), "ends_on": day(4), "stand_in_id": str(desk.omar.id)}

    later = call("PUT", "me/leave/", dates(2, 4)).json()["leave"]
    assert (later["now"], later["decides"], later["stand_in"]) == (False, None, None)
    assert Leave.objects.count() == 1
    assert call("DELETE", "me/leave/").json() == {"leave": None}
    assert call("DELETE", "me/leave/").json() == {"leave": None}
    assert AuditEntry.objects.filter(action="person.leave_ended").count() == 1


def test_the_manager_decides_where_nobody_was_chosen_or_the_one_who_was_is_away(desk):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        people.set_manager(ch, desk.sara.pz_person, desk.mona)
    call = caller(desk.sara)
    assert call("PUT", "me/leave/", dates(0, 4)).json()["leave"]["decides"] == named(desk.mona)
    go_on_leave(desk.omar)
    shown = call("PUT", "me/leave/", dates(0, 4, desk.omar)).json()["leave"]
    assert (shown["stand_in"], shown["decides"]) == (named(desk.omar), named(desk.mona))
    come_back(desk.omar)
    assert call("GET", "me/leave/").json()["leave"]["decides"] == named(desk.omar)
    User.objects.filter(id=desk.omar.id).update(is_active=False)
    assert call("GET", "me/leave/").json()["leave"]["decides"] == named(desk.mona), "requests go to nobody who left"
    go_on_leave(desk.mona)
    assert call("GET", "me/leave/").json()["leave"]["decides"] is None


@pytest.mark.parametrize(
    "days, code",
    [((3, 1), "ends_before_it_starts"), ((-9, -1), "leave_is_over")],
)
def test_days_that_cannot_be(desk, days, code):  # noqa: F811
    assert refusal(caller(desk.sara)("PUT", "me/leave/", dates(*days))) == (422, code)
    assert not Leave.objects.exists()


def test_nobody_stands_in_for_themselves_or_after_they_left(desk):  # noqa: F811
    call = caller(desk.sara)
    assert refusal(call("PUT", "me/leave/", dates(0, 1, desk.sara))) == (409, "own_stand_in")
    User.objects.filter(id=desk.omar.id).update(is_active=False)
    assert call("PUT", "me/leave/", dates(0, 1, desk.omar)).status_code == 422
    assert not Leave.objects.exists()


def test_the_database_keeps_the_days_in_order(desk):  # noqa: F811
    for wrong in ({"ends_on": date(2026, 1, 1)}, {"ends_on": date(2026, 1, 9), "stand_in": desk.sara}):
        with pytest.raises(IntegrityError), transaction.atomic(), changes.automatic():
            Leave.objects.create(user=desk.sara, starts_on=date(2026, 1, 2), **wrong)


@pytest.mark.feature("access")
class TestForSomebodyElse:
    def test_only_whoever_manages_people(self, desk, huda):  # noqa: F811
        path = f"people/{desk.sara.id}/leave/"
        for method in ("GET", "PUT", "DELETE"):
            assert caller(desk.mona)(method, path, dates(0, 1)).status_code == 403
        assert caller(huda)("PUT", path, dates(0, 1, desk.omar)).json()["leave"]["stand_in"] == named(desk.omar)
        assert caller(huda)("GET", path).json()["leave"]["now"]
        assert Leave.objects.get().set_by == huda

    def test_an_unknown_person_is_not_found_whatever_the_body(self, huda):
        for body in ({}, dates(0, 1)):
            assert caller(huda)("PUT", f"people/{uuid.uuid4()}/leave/", body).status_code == 404

    def test_naming_oneself_needs_a_reason_and_tells_the_person(self, desk, huda):  # noqa: F811
        path, call = f"people/{desk.sara.id}/leave/", caller(huda)
        refused = call("PUT", path, dates(0, 1, huda))
        assert refusal(refused) == (422, "reason_required")
        [line] = refused.json()["details"]["grows"]
        assert line == {"kind": "stand_ins", "id": str(desk.sara.id), "label": "Sara"}
        assert not Leave.objects.exists()
        assert call("PUT", path, dates(0, 1, huda) | {"reason": "Sara is ill"}).status_code == 200
        [entry] = AuditEntry.objects.filter(action="access.self_granted")
        assert (entry.reason, entry.actor_id) == ("Sara is ill", huda.id)
        [told] = Notification.objects.filter(title__contains="Huda")
        assert told.receiver_id == desk.sara.id

    def test_choosing_somebody_for_oneself_needs_none(self, desk):  # noqa: F811
        go_on_leave(desk.sara, desk.omar)
        assert not AuditEntry.objects.filter(action="access.self_granted").exists()


@pytest.mark.feature("access")
def test_others_learn_who_is_away_today_and_no_more(desk, make_user):  # noqa: F811
    away, left = make_user("away@example.com"), make_user("left@example.com")
    go_on_leave(desk.sara, desk.omar, (0, 4))
    go_on_leave(desk.omar, desk.mona, (1, 4))
    go_on_leave(away, None, (-3, 0))
    go_on_leave(left)
    User.objects.filter(id=left.id).update(is_active=False)
    told = caller(desk.mona)("GET", "people/away/").json()["results"]
    assert sorted(told, key=str) == sorted(
        [{"id": str(desk.sara.id), "until": day(4)}, {"id": str(away.id), "until": day(0)}], key=str
    )
    assert Client().get("/api/pz/people/away/").status_code == 401


def test_a_day_is_the_day_where_the_person_is(desk, monkeypatch):  # noqa: F811
    """At noon UTC it is tomorrow already on Kiritimati."""
    User.objects.filter(id=desk.sara.id).update(user_timezone="Pacific/Kiritimati")
    desk.sara.refresh_from_db()
    here = zones.today(desk.sara)
    with changes.change(desk.sara) as ch:
        leave.save(ch, desk.sara, here, here)
    assert set(leave.on_leave()) == {desk.sara.id}
    User.objects.filter(id=desk.sara.id).update(user_timezone="Pacific/Pago_Pago")
    assert leave.on_leave() == {}


def test_which_days_somebody_was_or_will_be_away(desk):  # noqa: F811
    """Also after they came back early and left again."""
    today = zones.today()

    def days(first, last):
        found = leave.days_of([desk.sara.id, desk.omar.id], today + timedelta(days=first), today + timedelta(days=last))
        assert found[desk.omar.id] == set()
        return sorted((each - today).days for each in found[desk.sara.id])

    assert days(-9, 9) == []
    go_on_leave(desk.sara, days=(-3, 4))
    assert days(-9, 9) == [*range(-3, 5)]
    assert (days(-1, 1), days(4, 9), days(5, 9)) == ([-1, 0, 1], [4], [])
    come_back(desk.sara)
    assert days(-9, 9) == [-3, -2, -1]
    go_on_leave(desk.sara, days=(2, 3))
    assert days(-9, 9) == [-3, -2, -1, 2, 3]
    go_on_leave(desk.sara, days=(0, 1))
    assert days(-9, 9) == [-3, -2, -1, 0, 1]
