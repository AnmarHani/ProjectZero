# SPDX-License-Identifier: AGPL-3.0-only

"""`manage.py pz_meetings_forget <email>` takes one participant out of every Meeting."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from projectzero.core.audit import read
from projectzero.core.audit_models import AuditEntry
from projectzero.items.meeting_models import Meeting
from plane.db.models import Issue, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]

LINA = {
    "kind": "invitee",
    "name": "Lina",
    "email": "Lina@Example.org",
    "user_id": None,
    "answers": [{"question": "Topic", "answer": "Prices"}],
}
OMAR = {"kind": "invitee", "name": "Omar", "email": "omar@example.org", "user_id": None, "answers": []}
GUEST = {"kind": "guest", "name": "", "email": "lina@example.org", "user_id": None}


@pytest.fixture
def project(workspace):
    return Project.objects.create(name="Sales", identifier="SAL", workspace=workspace, network=0)


def add(project, people, days=3, **values):
    issue = Issue.objects.create(name="Intro call", project=project)
    starts_at = timezone.now() + timedelta(days=days)
    return Meeting.objects.create(
        issue=issue, starts_at=starts_at, ends_at=starts_at + timedelta(hours=1), people=people, **values
    )


def run(*args):
    out = StringIO()
    call_command("pz_meetings_forget", *args, stdout=out)
    return out.getvalue()


def people(meeting):
    return Meeting.objects.get(id=meeting.id).people


def entries():
    return list(AuditEntry.objects.filter(action="meetings.person_forgotten"))


def test_the_address_goes_with_its_name_and_answers_from_every_meeting(project):
    both = add(project, [LINA, OMAR])
    guest = add(project, [GUEST, OMAR], days=-40)
    other = add(project, [OMAR])
    said = run("  LINA@example.ORG ")
    assert people(both) == [OMAR]
    assert people(guest) == [OMAR]
    assert people(other) == [OMAR]
    assert "from 2 Meeting(s)" in said
    assert "lina" not in said.lower()


def test_a_meeting_whose_item_was_deleted_is_emptied_too(project):
    gone = add(project, [LINA, OMAR])
    gone.issue = None
    gone.save()
    run("lina@example.org")
    assert people(gone) == [OMAR]


def test_the_audit_log_has_the_count_and_not_the_address(project, workspace):
    add(project, [LINA])
    add(project, [LINA, OMAR])
    run("lina@example.org")
    [entry] = entries()
    assert entry.actor_id is None
    assert entry.after == {"meetings": 2}
    assert entry.before is None
    assert "lina" not in str(vars(entry)).lower()
    rows = read.entries(workspace.owner, {"action": "meetings.person_forgotten"})
    [line] = read.shown(workspace.owner, rows, "en")
    assert line["sentence"] == "The system removed one participant's address, name and answers from 2 Meetings."
    [line] = read.shown(workspace.owner, rows, "ar")
    assert "2" in line["sentence"]


def test_an_address_in_no_meeting_is_recorded_as_none(project):
    meeting = add(project, [OMAR])
    before = Meeting.objects.get(id=meeting.id).updated_at
    assert "from 0 Meeting(s)" in run("nobody@example.org")
    assert Meeting.objects.get(id=meeting.id).updated_at == before
    [entry] = entries()
    assert entry.after == {"meetings": 0}


def test_a_dry_run_only_counts(project):
    meeting = add(project, [LINA])
    assert "1 Meeting(s) name this address" in run("lina@example.org", "--dry-run")
    assert people(meeting) == [LINA]
    assert entries() == []


def test_a_meeting_that_still_follows_calendly_is_named(project):
    add(project, [LINA], source_event="https://api.calendly.com/scheduled_events/ABC")
    add(project, [LINA], days=-40, source_event="https://api.calendly.com/scheduled_events/OLD")
    add(project, [LINA])
    said = run("lina@example.org")
    assert "from 3 Meeting(s)" in said
    assert "1 of them still follow Calendly" in said


@pytest.mark.parametrize("given", ["", "lina", "lina@", "not an address@example.org"])
def test_something_else_than_an_address_is_refused(project, given):
    meeting = add(project, [LINA])
    with pytest.raises(CommandError):
        run(given)
    assert people(meeting) == [LINA]
    assert entries() == []
