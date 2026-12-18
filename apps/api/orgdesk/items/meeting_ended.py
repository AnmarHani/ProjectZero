# SPDX-License-Identifier: AGPL-3.0-only

"""After a Meeting, its assignees are asked whether it is done (FR-33.30 to FR-33.34, design 11.12 "After a Meeting").

    asked(user)                         # GET meetings/ended/, for the window that opens when the person enters
    answer(user, item_id, "later")      # POST meetings/ended/{item_id}/

A Meeting is asked about while it ended within the last 30 days, was not cancelled in Calendly, and its item exists,
is not archived and is still open: its status is in neither the Completed nor the Cancelled group. Only an assignee who
may edit work items in a project read through a role is asked, so never about a request. "Done" and "Didn't happen" are
Plane's own change of the item's status, sent by the window as the person (D-10); this module keeps only "Later" and
"Keep open". The question names no participant, and nothing here is a notice, a log line or an audit entry.
"""

from datetime import UTC, timedelta

from django.db.models import Q
from django.utils import timezone

from orgdesk.core.errors import NotFound
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE
from orgdesk.items.meeting_models import Meeting, MeetingQuestion
from orgdesk.org import access
from plane.db.models import IssueAssignee, State

ASKED_FOR = timedelta(days=30)
LATER_BY = timedelta(days=1)
MOST = 10
LATER, KEEP_OPEN = "later", "keep_open"
ANSWERS = (LATER, KEEP_OPEN)
# Plane's groups of a status that closes an item, and the one each answer sets.
CLOSED = ("completed", "cancelled")
DONE, NOT_HELD = "completed", "cancelled"


def _open_ones(user_id, now):
    """The ended Meetings that this person may be asked about, whatever they answered before."""
    projects, _ = access.readable(user_id)
    writable = [place[PROJECT] for place in access.places_with(user_id, PROJECT_ITEMS_WRITE) if PROJECT in place]
    theirs = IssueAssignee.objects.filter(assignee_id=user_id, deleted_at=None).values("issue_id")
    return Meeting.objects.filter(
        issue__in=theirs,
        issue__project__in=projects.filter(id__in=writable),
        issue__deleted_at=None,
        issue__archived_at=None,
        cancelled_at=None,
        ends_at__lte=now,
        ends_at__gt=now - ASKED_FOR,
    ).exclude(issue__state__group__in=CLOSED)


def asked(user, now=None):
    """`{meetings: [...], more}`: at most 10, the most recent first, and how many more wait."""
    now = now or timezone.now()
    answered = MeetingQuestion.objects.filter(Q(stopped=True) | Q(ask_after__gt=now), user=user).values("meeting_id")
    rows = _open_ones(user.id, now).exclude(id__in=answered).order_by("-ends_at", "id")
    total = rows.count()
    shown = list(rows.select_related("issue", "issue__project")[:MOST])
    states = _states({row.issue.project_id for row in shown})
    return {
        "meetings": [
            {
                "item_id": row.issue_id,
                "project_id": row.issue.project_id,
                "project_identifier": row.issue.project.identifier,
                "sequence_id": row.issue.sequence_id,
                "name": row.issue.name,
                "starts_at": row.starts_at.astimezone(UTC),
                "ends_at": row.ends_at.astimezone(UTC),
                "no_show": row.no_show,
                "done_state_id": states.get((row.issue.project_id, DONE)),
                "not_held_state_id": states.get((row.issue.project_id, NOT_HELD)),
            }
            for row in shown
        ],
        "more": total - len(shown),
    }


def answer(user, item_id, given, now=None):
    """Keep "Later" or "Keep open" for this person. NotFound when the Meeting is not one they are asked about."""
    now = now or timezone.now()
    row = _open_ones(user.id, now).filter(issue_id=item_id).first()
    if row is None:
        raise NotFound()
    later = given == LATER
    MeetingQuestion.objects.update_or_create(
        meeting=row, user=user, defaults={"ask_after": now + LATER_BY if later else None, "stopped": not later}
    )


def _states(project_ids):
    """{(project ID, group): the ID of the group's first status by Plane's order}."""
    found = {}
    rows = State.objects.filter(project__in=project_ids, group__in=(DONE, NOT_HELD)).order_by("sequence", "id")
    for project_id, group, state_id in rows.values_list("project_id", "group", "id"):
        found.setdefault((project_id, group), state_id)
    return found
