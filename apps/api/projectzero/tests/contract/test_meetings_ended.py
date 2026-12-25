# SPDX-License-Identifier: AGPL-3.0-only

"""After a Meeting, its assignees are asked whether it is done."""

import json
from datetime import UTC, timedelta

import pytest
from django.utils import timezone

from projectzero.core.audit_models import AuditEntry
from projectzero.items import meeting_ended
from projectzero.items.meeting_models import Meeting, MeetingQuestion
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give
from projectzero.tests.office import make_project
from plane.db.models import Issue, IssueAssignee, Notification, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

PERSON = {"kind": "invitee", "name": "Lina", "email": "lina@example.org", "user_id": None}


@pytest.fixture
def office(workspace, make_user):
    """Sara works in Sales; Ali only reads it."""
    sales = make_project(workspace, "Sales", "SAL")
    sara, ali = make_user("sara@example.com"), make_user("ali@example.com")
    give(sara, "editor", {"project": sales.id})
    give(ali, "reader", {"project": sales.id})
    return {"sales": sales, "sara": sara, "ali": ali}


def meeting(project, *people, ended=timedelta(hours=1), name="Intro call", state="unstarted", **values):
    issue = Issue.objects.create(name=name, project=project, state=project.states[state])
    for person in people:
        IssueAssignee.objects.create(issue=issue, assignee=person, project=project, workspace=project.workspace)
    ends_at = timezone.now() - ended
    Meeting.objects.create(
        issue=issue, starts_at=ends_at - timedelta(hours=1), ends_at=ends_at, people=[PERSON], **values
    )
    return issue


def ended(user):
    answer = caller(user)("GET", "meetings/ended/")
    assert answer.status_code == 200
    return answer.json()


def names(user):
    return [row["name"] for row in ended(user)["meetings"]]


def say(user, item, answer):
    return caller(user)("POST", f"meetings/ended/{item.id}/", {"answer": answer})


@pytest.mark.feature("meetings")
def test_an_assignee_is_asked_about_an_ended_meeting_that_is_open(office):
    sales, sara = office["sales"], office["sara"]
    item = meeting(sales, sara, no_show="all")
    row = Meeting.objects.get(issue=item)
    assert ended(sara) == {
        "meetings": [
            {
                "item_id": str(item.id),
                "project_id": str(sales.id),
                "project_identifier": "SAL",
                "sequence_id": item.sequence_id,
                "name": "Intro call",
                "starts_at": row.starts_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
                "ends_at": row.ends_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
                "no_show": "all",
                "done_state_id": str(sales.states["completed"].id),
                "not_held_state_id": str(sales.states["cancelled"].id),
            }
        ],
        "more": 0,
    }
    assert "lina" not in json.dumps(ended(sara)).lower(), "no participant is named"


@pytest.mark.feature("meetings")
def test_who_is_not_asked_and_about_what(office, make_user):
    sales, sara, ali = office["sales"], office["sara"], office["ali"]
    meeting(sales, ali, name="read only")
    meeting(sales, name="nobody assigned")
    meeting(sales, sara, ended=-timedelta(minutes=5), name="not ended")
    meeting(sales, sara, ended=timedelta(days=31), name="too old")
    meeting(sales, sara, state="completed", name="done")
    meeting(sales, sara, state="cancelled", name="did not happen")
    meeting(sales, sara, cancelled_at=timezone.now(), name="cancelled in Calendly")
    Issue.objects.filter(id=meeting(sales, sara, name="archived").id).update(archived_at=timezone.now())
    Issue.objects.filter(id=meeting(sales, sara, name="deleted").id).update(deleted_at=timezone.now())
    meeting(sales, sara, state="started", name="asked")
    assert names(sara) == ["asked"]
    assert names(ali) == []
    stranger = make_user("stranger@example.com")
    meeting(sales, stranger, name="no role in the project")
    assert names(stranger) == []


@pytest.mark.feature("meetings")
def test_ten_at_most_and_the_most_recent_first(office):
    sales, sara = office["sales"], office["sara"]
    for hours in range(12, 0, -1):
        meeting(sales, sara, ended=timedelta(hours=hours), name=f"{hours} hours ago")
    asked = ended(sara)
    assert [row["name"] for row in asked["meetings"]] == [f"{hours} hours ago" for hours in range(1, 11)]
    assert asked["more"] == 2


@pytest.mark.feature("meetings")
def test_later_asks_again_a_day_later_and_only_that_person(office, make_user):
    sales, sara = office["sales"], office["sara"]
    omar = make_user("omar@example.com")
    give(omar, "editor", {"project": sales.id})
    item = meeting(sales, sara, omar)
    assert say(sara, item, "later").status_code == 204
    assert names(sara) == []
    assert names(omar) == ["Intro call"]
    tomorrow = timezone.now() + timedelta(days=1, minutes=1)
    assert [row["name"] for row in meeting_ended.asked(sara, tomorrow)["meetings"]] == ["Intro call"]


@pytest.mark.feature("meetings")
def test_keep_open_stops_asking_and_later_starts_again(office):
    sales, sara = office["sales"], office["sara"]
    item = meeting(sales, sara)
    assert say(sara, item, "keep_open").status_code == 204
    assert names(sara) == []
    assert meeting_ended.asked(sara, timezone.now() + timedelta(days=5))["meetings"] == []
    assert say(sara, item, "later").status_code == 204
    assert MeetingQuestion.objects.get().stopped is False


@pytest.mark.feature("meetings")
def test_a_meeting_that_somebody_closed_is_no_longer_asked_about(office):
    sales, sara = office["sales"], office["sara"]
    item = meeting(sales, sara)
    Issue.objects.filter(id=item.id).update(state=sales.states["completed"])
    assert names(sara) == []
    assert refusal(say(sara, item, "later")) == (404, "not_found")


def test_an_answer_about_a_meeting_one_is_not_asked_about_looks_like_none(office):
    sales, sara, ali = office["sales"], office["sara"], office["ali"]
    item = meeting(sales, ali)
    assert refusal(say(ali, item, "later")) == (404, "not_found")
    assert refusal(say(sara, item, "later")) == (404, "not_found")
    assert not MeetingQuestion.objects.exists()


def test_only_two_answers_are_kept(office):
    sales, sara = office["sales"], office["sara"]
    item = meeting(sales, sara)
    assert say(sara, item, "done").status_code == 422
    assert caller(sara)("POST", f"meetings/ended/{item.id}/", {}).status_code == 422
    assert not MeetingQuestion.objects.exists()


def test_a_project_without_those_statuses_offers_no_button(office):
    sales, sara = office["sales"], office["sara"]
    meeting(sales, sara)
    State.objects.filter(id=sales.states["cancelled"].id).update(deleted_at=timezone.now())
    [row] = ended(sara)["meetings"]
    assert row["done_state_id"] == str(sales.states["completed"].id)
    assert row["not_held_state_id"] is None


@pytest.mark.feature("meetings")
def test_the_question_tells_nobody_and_records_nothing(office):
    sales, sara = office["sales"], office["sara"]
    item = meeting(sales, sara)
    ended(sara)
    say(sara, item, "later")
    assert not Notification.objects.exists()
    assert not AuditEntry.objects.exists()


def test_a_question_goes_with_its_meeting(office):
    sales, sara = office["sales"], office["sara"]
    item = meeting(sales, sara)
    say(sara, item, "keep_open")
    Meeting.objects.filter(issue=item).delete()
    assert not MeetingQuestion.objects.exists()


def test_signed_out_is_refused(client):
    assert client.get("/api/pz/meetings/ended/").status_code == 401
