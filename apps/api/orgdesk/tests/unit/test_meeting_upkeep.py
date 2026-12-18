# SPDX-License-Identifier: AGPL-3.0-only

from datetime import UTC, date, datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from orgdesk.core import jobs
from orgdesk.core.job_models import Job
from orgdesk.core.models import OrgSettings
from orgdesk.items import meeting_upkeep
from orgdesk.items.meeting_models import Meeting
from plane.celery import app
from plane.db.models import Issue, Project

pytestmark = [pytest.mark.unit, pytest.mark.django_db]

NOW = datetime(2027, 3, 1, 12, tzinfo=UTC)
START = datetime(2027, 1, 10, 9, tzinfo=UTC)
PERSON = {"kind": "guest", "name": "Huda", "email": "huda@example.org", "user_id": None}


@pytest.fixture
def project(workspace):
    OrgSettings.get()
    OrgSettings.objects.update(timezone="Asia/Riyadh")
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


def item(project, **values):
    return Issue.objects.create(name="Kick-off", project=project, **values)


def add(issue=None, starts_at=START, hours=1, **values):
    values = {"place_kind": "online", "join_url": "https://meet.example.org/k", "people": [PERSON]} | values
    ends_at = starts_at + timedelta(hours=hours)
    return Meeting.objects.create(issue=issue, starts_at=starts_at, ends_at=ends_at, **values)


def upkeep(now=NOW):
    return meeting_upkeep.upkeep(now)


def dates(issue):
    issue = Issue.all_objects.get(pk=issue.pk)
    return issue.start_date, issue.target_date


@pytest.mark.fr("FR-33.5")
class TestDates:
    def test_plane_gets_the_days_of_the_meeting(self, project):
        kick_off = item(project)
        add(kick_off, starts_at=datetime(2027, 1, 10, 20, 30, tzinfo=UTC), hours=1)
        assert upkeep()["dates"] == 1
        assert dates(kick_off) == (date(2027, 1, 10), date(2027, 1, 11))

    def test_a_date_changed_by_hand_is_put_back(self, project):
        kick_off = item(project, start_date=date(2027, 1, 10), target_date=date(2027, 2, 1))
        add(kick_off)
        upkeep()
        assert dates(kick_off) == (date(2027, 1, 10), date(2027, 1, 10))

    def test_right_dates_are_left_alone(self, project):
        kick_off = item(project, start_date=date(2027, 1, 10), target_date=date(2027, 1, 10))
        add(kick_off)
        before = Issue.objects.get(pk=kick_off.pk).updated_at
        assert upkeep()["dates"] == 0
        assert Issue.objects.get(pk=kick_off.pk).updated_at == before

    def test_the_change_is_the_servers_quiet_work(self, project):
        """No history line and no new `updated_at`: nobody changed the item."""
        kick_off = item(project)
        add(kick_off)
        before = Issue.objects.get(pk=kick_off.pk).updated_at
        upkeep()
        assert Issue.objects.get(pk=kick_off.pk).updated_at == before

    def test_one_reading_of_the_settings_for_all_rows(self, project):
        for day in range(5):
            add(item(project), starts_at=START + timedelta(days=day))
        with CaptureQueriesContext(connection) as seen:
            upkeep()
        assert sum("od_core_orgsettings" in query["sql"] for query in seen.captured_queries) <= 1


@pytest.mark.fr("FR-33.27")
class TestDeletedItem:
    def test_a_row_made_by_hand_goes_with_its_item(self, project):
        marked, purged = item(project), item(project)
        add(marked), add(purged)
        Issue.objects.filter(pk=marked.pk).update(deleted_at=timezone.now())
        Issue.all_objects.filter(pk=purged.pk).delete()
        assert upkeep()["deleted"] == 2
        assert not Meeting.objects.exists()

    def test_a_meeting_whose_item_exists_stays(self, project):
        row = add(item(project))
        assert upkeep()["deleted"] == 0
        row.refresh_from_db()
        assert (row.people, row.join_url) == ([PERSON], "https://meet.example.org/k")

    def test_the_dates_of_a_deleted_item_are_left_alone(self, project):
        kick_off = item(project)
        add(kick_off)
        Issue.objects.filter(pk=kick_off.pk).update(deleted_at=timezone.now())
        assert upkeep()["dates"] == 0
        assert dates(kick_off) == (None, None)

    def test_a_row_that_follows_calendly_is_kept_until_it_has_ended(self, project, monkeypatch):
        """Calendly's reading would make it again (design 11.12). Without its field, the step is not yet needed."""
        monkeypatch.setattr(meeting_upkeep, "_follows_calendly", lambda: True)
        monkeypatch.setattr(meeting_upkeep, "SOURCE", "place")
        coming = add(starts_at=NOW + timedelta(days=1), place="Room 4")
        ended = add(starts_at=NOW - timedelta(days=1), place="Room 5")
        assert upkeep()["deleted"] == 2
        coming.refresh_from_db()
        assert (coming.people, coming.more_people, coming.place, coming.place_kind, coming.join_url) == (
            [],
            0,
            "",
            "",
            "",
        )
        assert not Meeting.objects.filter(pk=ended.pk).exists()
        assert upkeep()["deleted"] == 0, "an emptied row is not counted again"


@pytest.mark.fr("FR-33.26")
class TestPeople:
    def test_answers_go_30_days_after_the_end(self, project):
        answered = PERSON | {"answers": [{"question": "Topic?", "answer": "Budget"}]}
        row = add(item(project), people=[answered, PERSON])
        assert upkeep(row.ends_at + timedelta(days=29))["answers"] == 0
        assert upkeep(row.ends_at + timedelta(days=30))["answers"] == 1
        row.refresh_from_db()
        assert (row.people, row.emptied) == ([PERSON, PERSON], Meeting.Emptied.ANSWERS)
        assert upkeep(row.ends_at + timedelta(days=31))["answers"] == 0

    def test_people_of_a_cancelled_meeting_go_30_days_after_the_cancellation(self, project):
        cancelled_at = START - timedelta(days=5)
        row = add(item(project), cancelled_at=cancelled_at, more_people=3)
        assert upkeep(cancelled_at + timedelta(days=29))["people"] == 0
        assert upkeep(cancelled_at + timedelta(days=30))["people"] == 1
        row.refresh_from_db()
        assert (row.people, row.more_people, row.emptied) == ([], 0, Meeting.Emptied.PEOPLE)
        assert Meeting.objects.filter(pk=row.pk).exists(), "the Meeting itself stays"
        assert upkeep(cancelled_at + timedelta(days=60))["people"] == 0

    def test_a_coming_meeting_keeps_its_people(self, project):
        row = add(item(project), starts_at=NOW + timedelta(days=3))
        assert upkeep() == {"dates": 1, "deleted": 0, "people": 0, "answers": 0}
        row.refresh_from_db()
        assert (row.people, row.emptied) == ([PERSON], "")


class TestTheJob:
    def test_one_waits_at_a_time(self, project):
        first, second = meeting_upkeep.queue(), meeting_upkeep.queue()
        assert first == second
        job = Job.objects.get()
        assert (job.kind, job.payload, job.private) == ("meetings.tick", {}, False)

    def test_it_does_the_upkeep(self, project):
        kick_off = item(project)
        add(kick_off)
        job_id = meeting_upkeep.queue()
        Job.objects.filter(id=job_id).update(run_at=timezone.now())
        assert jobs.run_job(job_id) is True
        assert dates(kick_off) == (date(2027, 1, 10), date(2027, 1, 10))
        assert Job.objects.get(id=job_id).state == "done"

    def test_nothing_about_people_is_kept_in_the_job(self, project):
        add(item(project), people=[PERSON | {"answers": [{"question": "Topic?", "answer": "Budget"}]}])
        job_id = meeting_upkeep.queue()
        jobs.run_job(job_id)
        job = Job.objects.get(id=job_id)
        assert "huda" not in f"{job.payload} {job.last_error}".lower()

    def test_beat_queues_it_every_15_minutes(self):
        entry = app.conf.beat_schedule["od-meetings-tick"]
        assert entry["task"] == "orgdesk.items.meeting_tasks.tick"
        assert entry["schedule"].run_every == timedelta(minutes=15)
        assert entry["task"] in app.tasks
