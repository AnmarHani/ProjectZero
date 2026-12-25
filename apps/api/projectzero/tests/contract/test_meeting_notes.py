# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta
from uuid import uuid4

import pytest
from crum import impersonate

from projectzero.items.calendly import reading
from projectzero.items.meeting_models import Meeting, MeetingFollowUp
from projectzero.tests.contract.test_personal_meeting_calendar import CALENDAR, START, appointment, create_meeting
from projectzero.tests.desk import caller
from projectzero.tests.give import give, take
from projectzero.tests.office import make_project
from plane.db.models import Issue, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]


@pytest.fixture
def meeting_people(workspace, make_user):
    return tuple(make_user(f"{name}@example.org", display_name=name) for name in ("host", "guest", "reader", "other"))


def notes_body(action):
    return {
        "revision": 0,
        "description": "CANARY meeting context",
        "agenda": "CANARY agenda",
        "outcomes": "CANARY decision",
        "actions": [{"id": str(action), "text": "CANARY action item"}],
    }


def note_path(meeting_id):
    return f"meetings/{meeting_id}/notes/"


def test_host_saves_revision_and_full_readers_cannot_edit(meeting_people):
    host, guest, reader, other = meeting_people
    created = create_meeting(host, appointment(guest))
    path = note_path(created["id"])
    meeting_path = f"{CALENDAR}{created['id']}/"
    ask = caller(host)
    share = f"meetings/shares/{reader.id}/"
    assert ask("PUT", share).status_code == 204
    assert caller(reader)("PUT", f"meetings/shares/{other.id}/").status_code == 204
    assert ask("GET", path).json()["revision"] == 0

    body = notes_body(uuid4())
    saved = ask("PUT", path, body)
    assert saved.status_code == 200, saved.content
    data = saved.json()
    assert data["revision"] == 1 and data["can_edit"] is True
    assert data["actions"] == [body["actions"][0] | {"converted": False, "task": None}]
    assert ask("PUT", path, body).json() == data
    conflict = ask("PUT", path, body | {"description": "Stale changes"})
    assert conflict.status_code == 409

    refreshed = ask("PUT", meeting_path, appointment(guest, starts=START + timedelta(minutes=5)))
    assert refreshed.status_code == 200, refreshed.content
    assert "CANARY" not in refreshed.content.decode()
    assert ask("GET", path).json() == data
    for reader_user in (guest, reader):
        with_access = caller(reader_user)
        assert with_access("GET", path).json() == data | {"can_edit": False, "destinations": []}
        assert with_access("PUT", path, body).status_code == 403
    unknown = caller(other)("GET", note_path(uuid4()))
    assert caller(other)("GET", path).content == unknown.content
    assert ask("DELETE", share).status_code == 204
    assert caller(reader)("GET", path).status_code == 404
    assert caller(guest)("GET", path).status_code == 200
    assert not Notification.objects.exists()


def test_project_readers_and_imported_hosts_share_notes_across_calendar_refresh(workspace, meeting_people):
    host, guest, reader, other = meeting_people
    project = make_project(workspace, "Work", "WRK")
    project.guest_view_all_features = True
    project.save(update_fields=["guest_view_all_features"])
    give(host, "editor", {"project": project.id})
    give(reader, "reader", {"project": project.id})
    with impersonate(host):
        item = Issue.objects.create(project=project, name="Review")
    row = Meeting.objects.create(
        issue=item,
        starts_at=START,
        ends_at=START + timedelta(hours=1),
        hosts=[{"name": "Host", "user_id": str(host.id)}],
        source_event="https://api.calendly.com/scheduled_events/example",
    )
    path = note_path(row.pk)
    body = notes_body(uuid4())
    response = caller(host)("PUT", path, body)
    assert response.status_code == 200, response.content

    event = {
        "uri": row.source_event,
        "name": "Moved briefing",
        "starts_at": START + timedelta(minutes=10),
        "ends_at": row.ends_at,
        "place": "Updated room",
        "place_kind": "physical",
        "join_url": "",
        "join_state": "",
        "hosts": [{"name": "Host", "email": host.email}],
    }
    assert reading.apply_project(row.pk, event, None) == reading.CHANGED
    row.refresh_from_db()
    assert row.starts_at == event["starts_at"] and row.place == event["place"]
    item_path = f"items/{item.pk}/meeting/notes/"
    for reader_user, editable in ((host, True), (reader, False)):
        response = caller(reader_user)("GET", item_path)
        assert response.status_code == 200, response.content
        assert response.json()["description"] == body["description"]
        assert response.json()["can_edit"] is editable
    for viewer in (guest, other):
        assert caller(viewer)("GET", path).status_code == 404
    assert caller(reader)("PUT", path, body).status_code == 403


def test_follow_up_is_explicit_idempotent_and_link_is_permission_checked(workspace, meeting_people):
    host, guest, reader, other = meeting_people
    created = create_meeting(host, appointment(guest))
    action_id = uuid4()
    path = note_path(created["id"])
    target_path = f"{path}actions/{action_id}/task/"
    destination = make_project(workspace, "Purchasing", "BUY")
    inaccessible = make_project(workspace, "Closed", "CLS")
    grant = give(host, "editor", {"project": destination.id})
    viewer_grant = give(guest, "editor", {"project": destination.id})
    give(reader, "reader", {"project": inaccessible.id})
    assert caller(host)("PUT", f"meetings/shares/{reader.id}/").status_code == 204
    assert caller(host)("PUT", path, notes_body(action_id)).status_code == 200

    host_call = caller(host)
    meta = host_call("GET", path).json()
    assert meta["destinations"] == [{"id": str(destination.id), "name": "Purchasing"}]
    draft = {"project_id": str(destination.id), "title": "Order hardware", "description": "Check <Stock> first."}
    assert caller(guest)("POST", target_path, draft).status_code == 403
    assert caller(other)("POST", target_path, draft).status_code == 404
    assert host_call("POST", target_path, draft | {"project_id": str(inaccessible.id)}).status_code == 404
    assert not Issue.objects.exists()

    response = host_call("POST", target_path, draft)
    assert response.status_code == 201, response.content
    [action] = response.json()["actions"]
    assert action["converted"] is True
    task = Issue.objects.get(project=destination)
    assert action["task"] == {"id": str(task.id), "ref": f"BUY-{task.sequence_id}"}
    assert task.name == draft["title"] and task.created_by_id == host.id
    assert task.description_html == "<p>Check &lt;Stock&gt; first.</p>"
    assert "CANARY" not in str([task.name, task.description_html])
    repeat = host_call("POST", target_path, draft | {"title": "Different on retry"})
    assert repeat.status_code == 200 and repeat.json()["actions"] == [action]
    assert MeetingFollowUp.objects.filter(meeting_id=created["id"]).count() == 1
    assert Issue.objects.count() == 1
    assert not Notification.objects.exists()

    assert caller(guest)("GET", path).json()["actions"] == [action]
    assert caller(reader)("GET", path).json()["actions"] == [action | {"task": None}]
    take(viewer_grant)
    assert caller(guest)("GET", path).json()["actions"] == [action | {"task": None}]
    take(grant)
    after_revoke = host_call("POST", target_path, draft)
    assert after_revoke.status_code == 200 and after_revoke.json()["actions"] == [action | {"task": None}]
    assert Issue.objects.count() == 1
