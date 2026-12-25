# SPDX-License-Identifier: AGPL-3.0-only

from datetime import UTC, date, datetime, timedelta
from threading import Thread

import pytest
from django.db import IntegrityError, connection, transaction

from projectzero.core.models import OrgSettings
from projectzero.items import meetings
from projectzero.items.field_models import ItemType
from projectzero.items.meeting_models import Meeting
from plane.bgtasks.deletion_task import soft_delete_related_objects
from plane.db.models import Issue, IssueType, Project

pytestmark = [pytest.mark.unit, pytest.mark.django_db]

START = datetime(2027, 1, 10, 9, tzinfo=UTC)


@pytest.fixture
def project(workspace):
    return Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)


def add(issue=None, **values):
    return Meeting.objects.create(issue=issue, **{"starts_at": START, "ends_at": START + timedelta(hours=1)} | values)


@pytest.mark.feature("meetings")
class TestType:
    def test_there_is_one(self, workspace):
        made = meetings.meeting_type()
        assert meetings.meeting_type() == made
        assert (made.key, made.category, made.name_en, made.name_ar) == ("meeting", "task", "Meeting", "اجتماع")
        assert IssueType.objects.get() == made.issue_type
        assert (made.issue_type.workspace, made.issue_type.name) == (workspace, "Meeting")

    @pytest.mark.django_db(transaction=True)
    def test_two_people_need_it_at_the_same_moment(self, workspace):
        found = []

        def ask():
            try:
                found.append(meetings.meeting_type())
            finally:
                connection.close()

        other = Thread(target=ask)
        with transaction.atomic():
            made = meetings.meeting_type()
            other.start()
            other.join(1)
            assert other.is_alive(), "it did not wait"
        other.join(20)
        assert found == [made]
        assert (ItemType.objects.count(), IssueType.all_objects.count()) == (1, 1)

    def test_it_belongs_to_no_place(self, project):
        def make(**values):
            issue_type = IssueType.objects.create(workspace=project.workspace, name="x")
            return ItemType.objects.create(issue_type=issue_type, category="task", name_en="x", **values)

        meetings.meeting_type()
        for wrong in ({}, {"project": project, "key": "x"}, {"key": "meeting"}):
            with pytest.raises(IntegrityError), transaction.atomic():
                make(**wrong)
        make(project=project)
        make(project=project)


@pytest.mark.feature("meetings")
@pytest.mark.parametrize(
    "starts, hours, first, last",
    [
        ("2027-01-10T12:00", 1, 10, 10),
        ("2027-01-10T23:30", 1, 11, 11),
        ("2027-01-10T20:30", 1, 10, 11),
        ("2027-01-10T20:00", 1, 10, 10),
    ],
    ids=["noon", "after midnight", "across midnight", "until midnight"],
)
def test_days_are_those_of_the_organization(db, starts, hours, first, last):
    OrgSettings.get()
    OrgSettings.objects.update(timezone="Asia/Riyadh")
    starts = datetime.fromisoformat(f"{starts}+00:00")
    days = date(2027, 1, first), date(2027, 1, last)
    assert meetings.days(starts, starts + timedelta(hours=hours)) == days


class TestRow:
    def test_it_ends_after_it_starts(self, db):
        with pytest.raises(IntegrityError, match="pz_items_meeting_ends_later"), transaction.atomic():
            add(ends_at=START)

    def test_the_row_outlives_its_item(self, project):
        """Plane marks an item as deleted, and after 60 days removes it."""
        marked, purged = (Issue.objects.create(name="Kick-off", project=project) for _ in range(2))
        rows = [add(marked), add(purged)]
        marked.delete()
        soft_delete_related_objects("db", "issue", marked.pk)
        Issue.all_objects.filter(pk=purged.pk).delete()
        for row in rows:
            row.refresh_from_db()
            assert row.issue_id is None


@pytest.mark.feature("meetings")
def test_people_are_matched_by_the_whole_address(make_user):
    sara = make_user("sara@example.org", display_name="Sara")
    make_user("gone@example.org", is_active=False)
    make_user("bot@example.org", is_bot=True)
    asked = ["Sara@Example.org", "gone@example.org", "bot@example.org", "sara@example.com", "Sara", ""]
    assert meetings.match(asked) == {"sara@example.org": sara.id}
