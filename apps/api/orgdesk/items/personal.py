# SPDX-License-Identifier: AGPL-3.0-only

"""Personal tasks: reminders, the next one of a task that repeats, and moving one into a project.

Nothing here is written to the log: an entry would tell others that a task exists.
"""

import json
from datetime import datetime
from functools import partial
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from orgdesk.core import jobs, notify
from orgdesk.core.job_models import Job
from orgdesk.items import repeat
from orgdesk.items.personal_models import PersonalTask
from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activities_task import issue_activity
from plane.bgtasks.issue_description_version_task import issue_description_version_task
from plane.bgtasks.webhook_task import model_activity
from plane.db.models import Profile
from plane.utils.host import base_host

REMINDER = "personal_task.reminder"

notify.register_kind(REMINDER, about_item=False, needs_action=True, private=True)


def today(user):
    return timezone.localdate(timezone=ZoneInfo(user.user_timezone))


@transaction.atomic
def save(task, values):
    """Write what the owner changed, and do what follows from it. For a change, `task` is a locked row."""
    was_done = task.done_at is not None
    for name, value in (values | _repeat(task, values)).items():
        setattr(task, name, value)
    if "remind_at" in values:
        task.reminded_at = None
    task.save()
    if "remind_at" in values:
        _plan_reminder(task)
    if task.done_at and not was_done and task.repeat and not task.next:
        _add_next(task)
    elif was_done and not task.done_at:
        _take_back_next(task)


def _repeat(task, values):
    """The due date and the rule go together. A task that repeats from no date starts today, and one that loses its
    date stops."""
    if not values.keys() & {"due_on", "repeat"}:
        return {}
    due, rule = values.get("due_on", task.due_on), values.get("repeat", task.repeat)
    if not rule or (due is None and "repeat" not in values):
        return {"repeat": None}
    due = due or today(task.owner)
    if "repeat" not in values and rule.get("days") == [task.due_on.weekday()]:
        # Every Monday, and now due on a Tuesday: every Tuesday.
        rule = {**rule, "days": None}
    return {"due_on": due, "repeat": repeat.starting(rule, due)}


def _add_next(task):
    # In a profile 0 is Sunday, in a rule 0 is Monday.
    week_starts = (Profile.objects.get(user=task.owner).start_of_the_week - 1) % 7
    due = repeat.next_date(task.repeat, task.due_on, today(task.owner), week_starts)
    new = PersonalTask(owner=task.owner, due_on=due, repeat=task.repeat, **_copied(task))
    if task.remind_at:
        # At the same time of the day, also when the clocks change in between.
        there = task.remind_at.astimezone(ZoneInfo(task.owner.user_timezone))
        new.remind_at = datetime.combine(there.date() + (due - task.due_on), there.time(), there.tzinfo)
    new.save()
    _plan_reminder(new)
    task.next = new
    task.save(update_fields=["next"])


def _take_back_next(task):
    """The tick was a mistake. The next task goes again, unless the owner has worked with it."""
    new = task.next
    if new and not new.done_at and _copied(new) == _copied(task):
        new.delete()
        task.next = None


def _copied(task):
    return {
        "title": task.title,
        "notes": task.notes,
        "priority": task.priority,
        "checklist": [{**entry, "done": False} for entry in task.checklist],
    }


def _plan_reminder(task):
    key = f"remind:{task.id}"
    Job.objects.filter(dedupe_key=key, state=Job.State.QUEUED).delete()
    if task.remind_at:
        about = {"owner": str(task.owner_id), "task": str(task.id)}
        jobs.enqueue("items.remind", about, run_at=task.remind_at, dedupe_key=key, private=True)


@jobs.handler("items.remind")
@transaction.atomic
def _remind(payload):
    waiting = PersonalTask.objects.of(payload["owner"]).filter(done_at=None, reminded_at=None)
    task = waiting.select_for_update().filter(id=payload["task"], remind_at__lte=timezone.now()).first()
    if not task:
        return
    notify.send(
        REMINDER,
        [task.owner_id],
        title_key="personal.reminder_title",
        text_key="personal.reminder_due" if task.due_on else "personal.reminder_text",
        params={"title": task.title, "due": task.due_on},
        open={"type": "personal_task", "page": f"profile/{task.owner_id}/personal-tasks/?task={task.id}"},
    )
    task.reminded_at = timezone.now()
    task.save(update_fields=["reminded_at"])


def move(task, project):
    """Make it an ordinary work item, as Plane makes one. There is no way back, because its members have seen it.

    Runs in a transaction. The caller has checked that the owner may add work items to the project."""
    written = {
        "name": task.title,
        "description_html": _as_html(task),
        "priority": task.priority,
        "target_date": task.due_on and task.due_on.isoformat(),
        "assignee_ids": [str(task.owner_id)],
    }
    about = {
        "project_id": project.id,
        "workspace_id": project.workspace_id,
        "default_assignee_id": project.default_assignee_id,
    }
    body = IssueCreateSerializer(data=written, context=about)
    body.is_valid(raise_exception=True)
    item = body.save()
    task.delete()
    transaction.on_commit(partial(_tell_plane, item, project.workspace.slug, written), robust=True)
    return item


def _as_html(task):
    """The notes and the checklist in the form of Plane's editor."""
    notes = format_html_join("", "<p>{}</p>", ((line,) for line in task.notes.splitlines()))
    if not task.checklist:
        return notes or "<p></p>"
    entries = format_html_join(
        "",
        '<li data-type="taskItem" data-checked="{}"><label><input type="checkbox"{}></label><div><p>{}</p></div></li>',
        (
            (
                "true" if entry["done"] else "false",
                format_html(' checked="checked"') if entry["done"] else "",
                entry["text"],
            )
            for entry in task.checklist
        ),
    )
    return format_html('{}<ul data-type="taskList">{}</ul>', notes, entries)


def _tell_plane(item, slug, written):
    """What Plane starts after a new work item: its history, the first version of its text, and webhooks."""
    item_id, actor, origin = str(item.id), str(item.created_by_id), base_host(None, is_app=True)
    issue_activity.delay(
        type="issue.activity.created",
        requested_data=json.dumps(written),
        actor_id=actor,
        issue_id=item_id,
        project_id=str(item.project_id),
        current_instance=None,
        epoch=int(timezone.now().timestamp()),
        notification=True,
        origin=origin,
    )
    issue_description_version_task.delay(
        updated_issue=json.dumps(written), issue_id=item_id, user_id=actor, is_creating=True
    )
    model_activity.delay(
        model_name="issue",
        model_id=item_id,
        requested_data=written,
        current_instance=None,
        actor_id=actor,
        slug=slug,
        origin=origin,
    )
