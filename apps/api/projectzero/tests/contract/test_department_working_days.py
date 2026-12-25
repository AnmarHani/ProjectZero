# SPDX-License-Identifier: AGPL-3.0-only

"""A department works on the organization's days, or on its own week and holidays."""

from datetime import UTC, date, datetime

import pytest
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.core.calendar import org_calendar
from projectzero.core.calendar_models import Calendar, Holiday
from projectzero.req.models import Target
from projectzero.tests.desk import caller, desk, person, publish, refusal, send, with_steps  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("service_targets")]

TUESDAY = {"on": "2026-12-22", "name": {"en": "Founding day", "ar": "يوم التأسيس"}}
SUNDAY_TO_THURSDAY = [0, 1, 2, 3, 6]


def at(hour, minute=0, day=21):
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


@pytest.fixture
def path(desk):  # noqa: F811
    return f"departments/{desk.it.id}/working-days/"


@pytest.fixture
def mona(desk):  # noqa: F811
    """Manages IT."""
    return caller(desk.mona)


@pytest.fixture
def org_holiday():
    """The organization has a day off on Wednesday."""
    Holiday.objects.create(calendar=org_calendar(), on_date=date(2026, 12, 23), name_en="Organization")


def own(mona, path, **changes):
    answer = mona("PUT", path, {"own": True, "working_days": SUNDAY_TO_THURSDAY, "holidays": [TUESDAY], **changes})
    assert answer.status_code == 200, answer.content
    return answer.json()


def test_it_starts_with_the_organizations_days_and_keeps_its_own(desk, mona, path, org_holiday):  # noqa: F811
    organization = {"on": "2026-12-23", "name": {"en": "Organization", "ar": ""}}
    assert mona("GET", path).json() == {
        "own": False,
        "week_starts": 6,
        "working_days": SUNDAY_TO_THURSDAY,
        "holidays": [organization],
    }
    expected = {"own": True, "week_starts": 6, "working_days": SUNDAY_TO_THURSDAY, "holidays": [TUESDAY]}
    assert own(mona, path) == expected
    assert mona("GET", path).json() == expected
    desk.it.refresh_from_db()
    assert desk.it.calendar_id != org_calendar().id
    entry = AuditEntry.objects.get(action="department.working_days")
    assert entry.before == {"own": False}
    assert entry.after == {"own": True, "working_days": SUNDAY_TO_THURSDAY, "holidays": ["2026-12-22"]}

    assert own(mona, path, working_days=[0, 1, 2, 3])["working_days"] == [0, 1, 2, 3]
    changed = AuditEntry.objects.filter(action="department.working_days").latest("id")
    assert (changed.before, changed.after) == ({"working_days": SUNDAY_TO_THURSDAY}, {"working_days": [0, 1, 2, 3]})

    back = mona("PUT", path, {"own": False})
    assert back.json() == {
        "own": False,
        "week_starts": 6,
        "working_days": SUNDAY_TO_THURSDAY,
        "holidays": [organization],
    }
    assert list(Calendar.objects.values_list("id", flat=True)) == [org_calendar().id]


def test_a_holiday_of_the_department_moves_a_target_and_the_organizations_does_not(
    desk,  # noqa: F811
    mona,
    path,
    org_holiday,
    monkeypatch,
):
    monkeypatch.setattr(timezone, "now", lambda: at(16, 50))
    targets = {"none": {"response": 20}}
    kind = publish(desk.mona, desk.it, form=with_steps() | {"targets": targets}, resolvers=[person(desk.omar)])
    own(mona, path)

    # Ten minutes on Monday, Tuesday is the department's holiday, and the organization's Wednesday is worked.
    item = send(desk.sara, kind)
    assert Target.objects.of(item).get().due_at == at(9, 10, day=23)

    # Back on the organization's days, its Tuesday is worked again.
    mona("PUT", path, {"own": False})
    item = send(desk.sara, kind)
    assert Target.objects.of(item).get().due_at == at(9, 10, day=22)


def test_who_may_change_them_and_what_is_refused(desk, mona, path):  # noqa: F811
    assert caller(desk.omar)("GET", path).status_code == 403
    assert caller(desk.omar)("PUT", path, {"own": False}).status_code == 403
    assert refusal(mona("PUT", path, {"own": True, "working_days": []})) == (422, "no_working_days")
    assert refusal(mona("PUT", path, {"own": True, "working_days": [0], "holidays": [TUESDAY, TUESDAY]})) == (
        422,
        "holiday_twice",
    )
    assert refusal(mona("PUT", path, {"working_days": [0]})) == (422, "invalid")
    desk.it.refresh_from_db()
    assert desk.it.calendar_id is None
    assert Calendar.objects.count() <= 1
