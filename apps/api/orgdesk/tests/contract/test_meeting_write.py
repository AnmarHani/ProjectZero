# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from datetime import UTC, date, datetime

import pytest
from django.utils import timezone

from orgdesk.core.audit_models import AuditEntry
from orgdesk.core.job_models import Job
from orgdesk.core.models import OrgSettings
from orgdesk.items import meetings
from orgdesk.items.meeting_models import Meeting
from orgdesk.tests.desk import caller, desk, refusal, send  # noqa: F401
from orgdesk.tests.give import give, lend
from plane.db.models import Issue, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db]

BODY = {
    "starts_at": "2027-01-10T20:30:00+00:00",
    "ends_at": "2027-01-10T21:30:00+00:00",
    "place": "  Room 4 ",
    "join_url": "https://meet.example.org/k",
    "people": [{"name": "Lina", "email": "Lina@Example.org"}, {"name": " Omar "}],
}
ANSWERED = {
    "kind": "invitee",
    "name": "Lina",
    "email": "lina@example.org",
    "user_id": None,
    "answers": [{"question": "Topic", "answer": "Prices"}],
}


@pytest.fixture
def web(workspace):
    OrgSettings.get()
    OrgSettings.objects.update(timezone="Asia/Riyadh")
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


@pytest.fixture
def sara(make_user, web):
    """May add work items to the project."""
    sara = make_user("sara@example.com")
    give(sara, "editor", {"project": web.id})
    return sara


def item(project):
    return Issue.objects.create(name="Kick-off", project=project)


def put(user, issue_id, body=BODY):
    return caller(user)("PUT", f"items/{issue_id}/meeting/", body)


@pytest.mark.fr("FR-33.3")
class TestByHand:
    def test_an_item_becomes_a_meeting(self, web, sara):
        kick_off = item(web)
        answer = put(sara, kick_off.id)
        assert answer.status_code == 200
        assert answer.json() == {
            "item_id": str(kick_off.id),
            "starts_at": "2027-01-10T20:30:00Z",
            "ends_at": "2027-01-10T21:30:00Z",
            "place_kind": "",
            "place": "Room 4",
            "join_url": "https://meet.example.org/k",
            "join_state": "",
            "hosts": [],
            "people": [
                {"kind": "guest", "name": "Lina", "email": "Lina@Example.org", "user_id": None},
                {"kind": "guest", "name": "Omar", "email": "", "user_id": None},
            ],
            "more_people": 0,
            "moved": None,
            "cancelled": None,
            "emptied": "",
            "source": "manual",
            "set_in_calendly": False,
            "can_edit": True,
        }
        saved = Issue.objects.get(id=kick_off.id)
        assert saved.type_id == meetings.meeting_type().issue_type_id
        assert saved.updated_by_id == sara.id

    @pytest.mark.fr("FR-33.5")
    def test_plane_gets_its_days_at_once(self, web, sara):
        """20:30 to 21:30 UTC is 23:30 to 00:30 in Riyadh."""
        kick_off = item(web)
        put(sara, kick_off.id)
        saved = Issue.objects.get(id=kick_off.id)
        assert (saved.start_date, saved.target_date) == (date(2027, 1, 10), date(2027, 1, 11))

    def test_a_meeting_is_changed(self, web, sara):
        kick_off = item(web)
        Meeting.objects.create(
            issue=kick_off,
            starts_at=datetime(2027, 1, 9, 9, tzinfo=UTC),
            ends_at=datetime(2027, 1, 9, 10, tzinfo=UTC),
            place_kind="phone",
            hosts=[{"name": "Huda", "user_id": None}],
            people=[ANSWERED, {"kind": "guest", "name": "Gone", "email": "gone@example.org", "user_id": None}],
            more_people=4,
        )
        found = put(sara, kick_off.id).json()
        assert found["starts_at"] == "2027-01-10T20:30:00Z"
        assert found["people"] == [
            ANSWERED | {"email": "Lina@Example.org"},
            {"kind": "guest", "name": "Omar", "email": "", "user_id": None},
        ], "Lina keeps her kind and answers; whoever was left out is gone"
        assert (found["hosts"], found["more_people"]) == ([{"name": "Huda", "user_id": None}], 4)
        assert found["place_kind"] == "", "a new place has no kind"
        assert Meeting.objects.count() == 1

    def test_the_kind_of_place_stays_with_the_same_place(self, web, sara):
        kick_off = item(web)
        Meeting.objects.create(
            issue=kick_off,
            starts_at=datetime(2027, 1, 9, 9, tzinfo=UTC),
            ends_at=datetime(2027, 1, 9, 10, tzinfo=UTC),
            place_kind="online",
            join_url="https://meet.example.org/k",
        )
        body = BODY | {"place": "", "people": []}
        assert put(sara, kick_off.id, body).json()["place_kind"] == "online"

    @pytest.mark.fr("FR-33.15")
    def test_an_address_of_an_account_shows_the_account(self, web, sara, make_user):
        omar = make_user("omar@example.com")
        body = BODY | {"people": [{"name": "Somebody", "email": "OMAR@example.com"}, {"name": "Omar"}]}
        people = put(sara, item(web).id, body).json()["people"]
        assert [person["user_id"] for person in people] == [str(omar.id), None], "never by a name"

    @pytest.mark.fr("FR-33.26")
    def test_people_added_after_they_were_removed(self, web, sara):
        kick_off = item(web)
        Meeting.objects.create(
            issue=kick_off,
            starts_at=datetime(2027, 1, 9, 9, tzinfo=UTC),
            ends_at=datetime(2027, 1, 9, 10, tzinfo=UTC),
            emptied="people",
        )
        assert put(sara, kick_off.id).json()["emptied"] == ""
        assert put(sara, kick_off.id, BODY | {"people": []}).json()["emptied"] == ""

    @pytest.mark.fr("FR-33.24")
    def test_nothing_about_the_people_is_kept_elsewhere(self, web, sara):
        before = AuditEntry.objects.count()
        kick_off = item(web)
        put(sara, kick_off.id)
        assert AuditEntry.objects.count() == before
        kept = " ".join(f"{job.payload} {job.last_error}" for job in Job.objects.all()).lower()
        assert "lina" not in kept and "room 4" not in kept
        issue = Issue.objects.get(id=kick_off.id)
        assert "Lina" not in f"{issue.name} {issue.description_html}"


@pytest.mark.fr("FR-33.3")
class TestWho:
    def test_one_who_may_only_read_is_refused(self, web, make_user):
        viewer = make_user("viewer@example.com")
        give(viewer, "reader", {"project": web.id})
        kick_off = item(web)
        assert refusal(put(viewer, kick_off.id)) == (403, "forbidden")
        assert not Meeting.objects.exists()

    def test_one_cannot_tell_why_an_item_is_missing(self, web, sara, workspace):
        other = Project.objects.create(name="Ops", identifier="OPS", workspace=workspace, network=0)
        deleted = item(web)
        Issue.objects.filter(id=deleted.id).update(deleted_at=timezone.now())
        answers = [put(sara, id) for id in (item(other).id, uuid.uuid4(), deleted.id)]
        assert {(answer.status_code, answer.content) for answer in answers} == {(404, answers[0].content)}
        assert not Meeting.objects.exists()

    @pytest.mark.fr("FR-04.11")
    def test_emergency_access_changes_nothing_here(self, web, make_user):
        admin, kick_off = make_user("admin@example.com"), item(web)
        lend(admin, kick_off.id)
        assert refusal(put(admin, kick_off.id)) == (404, "not_found")

    def test_a_request_is_no_meeting(self, desk):  # noqa: F811
        request = send(desk.sara, desk.laptop)
        assert refusal(put(desk.sara, request.issue_id)) == (404, "not_found")
        assert not Meeting.objects.exists()

    def test_one_who_is_not_signed_in(self, web, client):
        assert client.put(f"/api/od/items/{item(web).id}/meeting/", BODY, "application/json").status_code == 401

    @pytest.mark.fr("FR-33.18")
    def test_a_meeting_that_follows_calendly_is_changed_there(self, web, sara, monkeypatch):
        monkeypatch.setattr(meetings, "follows_calendly", lambda row: True)
        kick_off = item(web)
        assert put(sara, kick_off.id).status_code == 200, "a new one follows nothing"
        assert refusal(put(sara, kick_off.id)) == (409, "set_in_calendly")


def problems(answer):
    assert refusal(answer) == (422, "invalid_meeting")
    return answer.json()["details"]["fields"]


class TestWhatIsRefused:
    @pytest.mark.parametrize(
        ("change", "found"),
        [
            ({"starts_at": None}, {"starts_at": ["required"]}),
            ({"starts_at": "2027-01-10T20:30:00"}, {"starts_at": ["not_a_datetime"]}),
            ({"ends_at": "tomorrow"}, {"ends_at": ["not_a_datetime"]}),
            ({"ends_at": "2027-01-10T20:30:00Z"}, {"ends_at": ["ends_before_start"]}),
            ({"ends_at": "2027-01-17T20:30:01Z"}, {"ends_at": ["lasts_too_long"]}),
            ({"place": "x" * 301}, {"place": ["too_long"]}),
            ({"place": "Room\n4"}, {"place": ["invalid"]}),
            ({"place": 4}, {"place": ["invalid"]}),
            ({"join_url": "javascript:alert(1)"}, {"join_url": ["not_a_link"]}),
            ({"join_url": "https://meet.example.org/\u202ek"}, {"join_url": ["not_a_link"]}),
            ({"people": "Lina"}, {"people": ["invalid"]}),
            ({"people": [{"name": "x"}] * 51}, {"people": ["too_many"]}),
            (
                {"people": [{"name": " "}, "Lina"]},
                {"people": {"0": {"name": ["required"]}, "1": {"name": ["required"]}}},
            ),
            ({"people": [{"name": "x" * 201}]}, {"people": {"0": {"name": ["too_long"]}}}),
            ({"people": [{"name": "Lina", "email": "lina"}]}, {"people": {"0": {"email": ["not_an_email"]}}}),
            (
                {"people": [{"name": "Lina", "email": "a@example.org"}, {"name": "L", "email": "A@example.org"}]},
                {"people": {"1": {"email": ["duplicate"]}}},
            ),
        ],
    )
    def test_each_wrong_part_is_named(self, web, sara, change, found):
        kick_off = item(web)
        assert problems(put(sara, kick_off.id, BODY | change)) == found
        assert not Meeting.objects.exists(), "nothing is saved"
        assert Issue.objects.get(id=kick_off.id).start_date is None

    def test_what_may_be_left_out(self, web, sara):
        body = {"starts_at": BODY["starts_at"], "ends_at": BODY["ends_at"]}
        found = put(sara, item(web).id, body).json()
        assert (found["place"], found["join_url"], found["people"]) == ("", "", [])

    def test_fifty_people_and_seven_days_are_allowed(self, web, sara):
        body = BODY | {"ends_at": "2027-01-17T20:30:00Z", "people": [{"name": f"P{n}"} for n in range(50)]}
        assert put(sara, item(web).id, body).status_code == 200

    def test_a_body_that_is_no_object(self, web, sara):
        assert refusal(put(sara, item(web).id, [])) == (422, "invalid")

    def test_the_message_says_what_to_do(self, web, sara):
        answer = put(sara, item(web).id, BODY | {"ends_at": BODY["starts_at"]})
        assert (
            answer.json()["message"] == "Some details of the meeting need a correction. Each one says what to change."
        )
