# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

from datetime import timedelta

import httpx
import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import secrets
from projectzero.items import meeting_upkeep
from projectzero.items.calendly import connection, personal, reading
from projectzero.items.meeting_models import Meeting, PersonalCalendly
from projectzero.tests.contract.test_calendly_connection import (  # noqa: F401
    HOST,
    JSON,
    TOKEN,
    admin,
    calendly,
    call,
)
from projectzero.tests.contract.test_calendly_reading import (  # noqa: F401
    EVENTS,
    INVITEE,
    books,
    event,
    invitee_calls,
    listing,
    office,
)
from plane.db.models import Issue
from plane.license.utils.encryption import decrypt_data

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]

URL = "/api/pz/meetings/calendly/"
READ = f"{URL}read-now/"
URI = f"{HOST}/users/BBBB2222"
OTHER = f"{HOST}/users/CC33"


def booking(code="EV1", user=URI, **more):
    return event(
        code, event_memberships=[{"user": user, "user_name": "Huda", "user_email": "other@example.org"}], **more
    )


@pytest.fixture
def person(workspace, make_user):
    user = make_user("host@example.org")
    browser = Client()
    browser.force_login(user)
    return user, browser


def test_personal_connection_has_no_admin_requirement_and_is_write_only(person, calendly, caplog, make_user):
    user, browser = person
    assert browser.get(URL).json()["state"] == "off"
    assert browser.post(READ).status_code == 409
    saved = browser.put(URL, {"token": TOKEN}, **JSON)
    assert saved.status_code == 200 and saved.json()["state"] == "pending"
    assert calendly.paths() == ["/users/me", "/scheduled_events"]
    assert dict(calendly.requests[-1].url.params) == {"user": URI, "count": "1"}
    row = PersonalCalendly.objects.get()
    assert row.user == user and row.uri == URI and decrypt_data(row.token) == TOKEN
    assert TOKEN not in row.token + saved.content.decode() + browser.get(URL).content.decode() + caplog.text
    assert not secrets.is_set(connection.TOKEN)
    stranger = Client()
    stranger.force_login(make_user("other@example.org"))
    assert stranger.get(URL).json()["state"] == "off"
    assert stranger.put(URL, {"token": TOKEN}, **JSON).status_code == 409
    assert stranger.delete(URL).json()["state"] == "off"
    assert PersonalCalendly.objects.get().user == user
    calendly.answers["/users/me"] = httpx.Response(401)
    assert browser.put(URL, {"token": "bad"}, **JSON).status_code == 422
    assert PersonalCalendly.objects.get().token == row.token


def test_verified_host_import_manual_and_periodic_reads_and_disconnect(person, calendly, make_user):
    user, browser = person
    guest = make_user(INVITEE["email"])
    personal.connect(user, TOKEN)
    now = timezone.now()
    books(calendly, booking(), booking("other", OTHER), booking("old", starts=now), booking("oneoff", kind=None))
    assert personal.run_due(now) == 1
    status = browser.get(URL).json()
    assert (status["state"], status["following"]) == ("ok", 2)
    assert status["last_ok_at"] and not Issue.all_objects.exists()
    row = Meeting.objects.get(source_event=f"{EVENTS}/EV1")
    assert row.owner == user and row.is_personal and row.hosts[0]["user_id"] == str(user.id)
    assert row.people[0]["user_id"] == str(guest.id)
    assert row.title == "Intro with Lina" and row.join_url == "https://zoom.us/j/123"
    assert len(invitee_calls(calendly)) == 2
    params = calendly.requests[2].url.params
    assert params["user"] == URI and "organization" not in params
    assert personal.run_due(now + timedelta(minutes=14)) == 0
    assert personal.run_due(now + timedelta(minutes=15)) == 1
    assert browser.post(READ).json()["state"] == "pending"
    assert browser.post(READ).json()["state"] == "pending"
    assert personal.run_due() == 1
    assert Meeting.objects.count() == 2 and len(invitee_calls(calendly)) == 2
    assert browser.delete(URL).json()["state"] == "off"
    assert not PersonalCalendly.objects.exists()
    assert personal.run_due(now + timedelta(days=1)) == 0
    assert Meeting.objects.count() == 2


def test_schedule_conflict_and_disconnect_during_network_call(person, calendly):
    user, _ = person
    personal.connect(user, TOKEN)
    books(calendly, booking())

    def interrupt(request):
        assert personal.run_due() == 0
        personal.disconnect(user)
        return listing([INVITEE])

    calendly.answers["/scheduled_events/EV1/invitees"] = interrupt
    assert personal.run_due() == 1
    assert not Meeting.objects.exists() and not PersonalCalendly.objects.exists()


def test_one_refusal_does_not_stop_another_calendar(person, calendly, make_user):
    user, _ = person
    other = make_user("other@example.org")
    personal.connect(user, TOKEN)
    calendly.answers["/users/me"] = httpx.Response(
        200, json={"resource": {"uri": OTHER, "name": "Other", "current_organization": calendly.organization}}
    )
    personal.connect(other, "other-token")

    def schedule(request):
        return httpx.Response(401) if request.url.params["user"] == URI else listing([])

    calendly.answers["/scheduled_events"] = schedule
    assert personal.run_due() == 2
    assert personal.status(user)["state"] == "refused"
    assert personal.status(other)["state"] == "ok"
    other.is_active = False
    other.save(update_fields=["is_active"])
    assert personal.run_due(timezone.now() + timedelta(days=1)) == 0


def test_moved_and_cancelled_booking_keeps_one_row(person, calendly):
    user, _ = person
    personal.connect(user, TOKEN)
    books(calendly, booking())
    personal.run_due()
    first = Meeting.objects.get()
    later = timezone.now() + timedelta(days=3)
    books(calendly, booking("EV2", starts=later))
    for old, new in [("EV1", "EV2"), ("EV2", None)]:
        if not new:
            books(calendly)
        calendly.answers[f"/scheduled_events/{old}"] = httpx.Response(
            200, json={"resource": booking(old, status="canceled", cancellation={"canceler_type": "host"})}
        )
        moved = INVITEE | {"rescheduled": True, "new_invitee": f"{EVENTS}/{new}/invitees/I"}
        calendly.answers[f"/scheduled_events/{old}/invitees"] = listing([moved] if new else [])
        personal.request_read(user)
        personal.run_due()
        row = Meeting.objects.get()
        assert row.pk == first.pk and row.source_event == f"{EVENTS}/EV2"
        assert row.starts_at == later and row.moved_from == first.starts_at
        assert bool(row.cancelled_at) is (not new)


@pytest.mark.feature("meetings")
@pytest.mark.parametrize("linked", [True, False], ids=["linked", "disconnected"])
@pytest.mark.parametrize("detached", [False, True], ids=["deleted", "gone"])
def test_personal_sync_follows_a_deleted_booking_without_recreating_it(
    office, person, calendly, admin, linked, detached
):
    user, _ = person
    personal.connect(user, TOKEN)
    books(calendly, booking())
    assert personal.run_due() == 1
    first = Meeting.objects.get()
    assert first.issue_id and first.owner_id == user.id
    if not linked:
        connection.disconnect(admin)
    now = timezone.now()
    Issue.all_objects.filter(pk=first.issue_id).update(deleted_at=now)
    if detached:
        Meeting.objects.filter(pk=first.pk).update(issue=None)
    meeting_upkeep.forget_deleted(now)
    assert personal.status(user)["following"] == 0

    # Another host's deleted booking must never be looked up with this person's connection.
    Meeting.objects.create(
        owner=office["nour"],
        source_event=f"{EVENTS}/OTHER",
        starts_at=first.starts_at,
        ends_at=first.ends_at,
    )
    later = now + timedelta(days=4)
    books(calendly, booking("EV2", starts=later))
    calendly.answers["/scheduled_events/EV1"] = httpx.Response(
        200, json={"resource": booking(status="canceled", cancellation={"canceler_type": "host"})}
    )
    moved = INVITEE | {"rescheduled": True, "new_invitee": f"{EVENTS}/EV2/invitees/I"}
    calendly.answers["/scheduled_events/EV1/invitees"] = listing([moved])
    calendly.requests.clear()
    personal.request_read(user)
    assert personal.run_due() == 1
    first.refresh_from_db()
    assert (first.source_event, first.starts_at) == (f"{EVENTS}/EV2", later)
    assert (first.title, first.people, first.hosts, first.join_url) == ("", [], [], "")
    assert personal.status(user)["following"] == 0
    assert Issue.all_objects.count() == 1 and Meeting.objects.count() == 2
    assert calendly.paths() == ["/scheduled_events", "/scheduled_events/EV1", "/scheduled_events/EV1/invitees"]


@pytest.mark.feature("meetings")
@pytest.mark.parametrize("during_read", [False, True], ids=["already-gone", "during-read"])
def test_an_ownerless_personal_booking_is_not_restored_by_a_later_read(person, calendly, during_read):
    user, _ = person
    personal.connect(user, TOKEN)
    books(calendly, booking())
    assert personal.run_due() == 1
    books(calendly, booking(updated_at="2027-01-01T00:00:00Z"))

    def remove_owner(request=None):
        Meeting.objects.update(owner=None)
        meeting_upkeep.forget_deleted(timezone.now())
        return listing([INVITEE])

    if during_read:
        calendly.answers["/scheduled_events/EV1/invitees"] = remove_owner
    else:
        remove_owner()
    calendly.requests.clear()
    personal.request_read(user)
    assert personal.run_due() == 1
    kept = Meeting.objects.get()
    assert kept.owner_id is None
    assert (kept.title, kept.people, kept.hosts, kept.join_url) == ("", [], [], "")
    assert personal.status(user)["following"] == 0
    assert invitee_calls(calendly) == (["/scheduled_events/EV1/invitees"] if during_read else [])


@pytest.mark.feature("meetings")
def test_a_move_during_the_invitee_read_does_not_recreate_the_old_booking(person, calendly):
    user, _ = person
    personal.connect(user, TOKEN)
    books(calendly, booking())
    assert personal.run_due() == 1
    first = Meeting.objects.get()
    books(calendly, booking(updated_at="2027-01-01T00:00:00Z"))

    def moved(request):
        Meeting.objects.filter(pk=first.pk).update(source_event=f"{EVENTS}/EV2")
        return listing([INVITEE])

    calendly.answers["/scheduled_events/EV1/invitees"] = moved
    personal.request_read(user)
    assert personal.run_due() == 1
    kept = Meeting.objects.get()
    assert (kept.pk, kept.source_event) == (first.pk, f"{EVENTS}/EV2")
    assert personal.status(user)["state"] == "ok"


def test_personal_read_attaches_to_project_and_keeps_item_after_org_disconnect(office, person, calendly, admin):
    user, _ = person
    books(calendly, booking())
    assert reading.read()["created"] == 1
    row = Meeting.objects.get()
    assert row.title == "Intro with Lina"
    Issue.all_objects.filter(pk=row.issue_id).update(name="Confidential project title")
    connection.disconnect(admin)
    personal.connect(user, TOKEN)
    later = timezone.now() + timedelta(days=4)
    books(calendly, booking(starts=later, name="Different"))
    personal.run_due()
    current = Meeting.objects.get()
    assert current.pk == row.pk and current.issue_id == row.issue_id
    assert current.owner == user and not current.is_personal
    assert current.starts_at == later and current.issue.name == "Confidential project title"
    assert current.title == "Different"


def test_org_read_does_not_change_a_preexisting_private_booking(person, calendly, call, admin, workspace):
    from projectzero.items.calendly_models import CalendlyLink
    from projectzero.tests.contract.test_calendly_connection import CALENDLY
    from projectzero.tests.contract.test_calendly_reading import INTRO
    from projectzero.tests.office import make_project

    user, _ = person
    personal.connect(user, TOKEN)
    books(calendly, booking())
    personal.run_due()
    assert call("PUT", CALENDLY, {"token": TOKEN}).status_code == 200
    CalendlyLink.objects.create(event_type=INTRO, name="Intro", project=make_project(workspace, "Sales", "SAL"))
    assert reading.read()["created"] == 0
    books(calendly)
    calendly.requests.clear()
    reading.read()
    assert calendly.paths() == ["/scheduled_events"]
    assert not Issue.all_objects.exists() and Meeting.objects.get().is_personal


@pytest.mark.parametrize("same_org", [True, False])
def test_explicit_project_link_applies_only_within_the_connected_organization(office, person, calendly, same_org):
    user, _ = person
    if not same_org:
        calendly.organization = f"{HOST}/organizations/DIFFERENT"
    personal.connect(user, TOKEN)
    books(calendly, booking())
    assert personal.run_due() == 1
    row = Meeting.objects.get()
    assert row.owner == user and row.is_personal is not same_org
    if same_org:
        assert row.issue.project_id == office["sales"].id
        assert reading.read()["created"] == 0
    else:
        assert row.issue is None
    assert Meeting.objects.count() == 1


@pytest.mark.parametrize("other_host", [False, True])
def test_personal_move_chain_checks_each_host(person, calendly, other_host):
    user, _ = person
    personal.connect(user, TOKEN)
    books(calendly, booking())
    personal.run_due()
    first = Meeting.objects.get()
    later = timezone.now() + timedelta(days=4)
    books(calendly, *([] if other_host else [booking("EV3", starts=later)]))
    for old, new in [("EV1", "EV2"), ("EV2", "EV3")]:
        host = URI + "OTHER" if old == "EV2" and other_host else URI
        calendly.answers[f"/scheduled_events/{old}"] = httpx.Response(
            200, json={"resource": booking(old, user=host, status="canceled")}
        )
        moved = INVITEE | {"rescheduled": True, "new_invitee": f"{EVENTS}/{new}/invitees/I"}
        calendly.answers[f"/scheduled_events/{old}/invitees"] = listing([moved])
    calendly.requests.clear()
    personal.request_read(user)
    assert personal.run_due() == 1
    row = Meeting.objects.get()
    assert row.id == first.id and row.owner_id == user.id
    if other_host:
        assert row.cancelled_at and row.source_event == first.source_event
        assert "/scheduled_events/EV2/invitees" not in calendly.paths()
    else:
        assert row.starts_at == later and row.moved_from == first.starts_at
        assert row.source_event == f"{EVENTS}/EV3" and row.cancelled_at is None
