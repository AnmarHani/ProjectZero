# SPDX-License-Identifier: AGPL-3.0-only

"""Time logged on work items, with a timer or by hand (FR-25.1), the person's week (FR-25.3) and locked periods
(FR-25.4). See `docs/plans/time-tracking.md`.

- Time is logged on a work item of a project whose switch "Time tracking" (Plane's `is_time_tracking_enabled`) is on,
  by a person who can open the item and holds `project.time.log` there. A request, an item lent by emergency access
  and an item in a project closed to the person look like an item that does not exist, as for Meetings.
- Whoever can open the item sees its entries, like its comments. A person's week holds only their own.
- People change and delete their own entries; holders of `project.time.manage` change and delete anybody's. Nobody
  touches an entry on or before the project's locked date. A manager's change to someone else's entry and every change
  of the lock are in the audit log, with IDs, days and minutes only: never the note.
- One running timer per person, kept by the database. Starting one stops the other first. A timer left for 12 hours
  is stopped at 12 hours and marked, so that the person is asked for the right time.
"""

from datetime import UTC, date, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone

from orgdesk.core import audit, jobs
from orgdesk.core.errors import Conflict, Invalid, NotFound, Refused
from orgdesk.core.permissions import PROJECT, PROJECT_TIME_LOG, PROJECT_TIME_MANAGE
from orgdesk.org import access
from orgdesk.proj.time_models import TimeEntry, TimeLock
from plane.db.models import Issue, Profile

KIND = "time.tick"
LIMIT = timedelta(hours=12)
MOST_MINUTES = 24 * 60
MOST_NOTE = 1000
# An item's list shows the newest; the total counts them all.
MOST_SHOWN = 200
MOST_ASKED = 10

LOCKED = "time.lock_changed"
CHANGED = "time.entry_changed"
DELETED = "time.entry_deleted"

audit.register_action(LOCKED, "project", keys=("locked_until",))
audit.register_action(CHANGED, "work_item", keys=("user_id", "entry_date", "minutes"))
audit.register_action(DELETED, "work_item", keys=("user_id", "entry_date", "minutes"))

RUNNING = Q(started_at__isnull=False, ended_at__isnull=True)


def _zone(user):
    try:
        return ZoneInfo(user.user_timezone or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _today(user):
    return timezone.now().astimezone(_zone(user)).date()


def _items(user_id):
    """The work items that the person may open in a project, as `meetings.read_for` has them."""
    projects, _ = access.readable(user_id)
    return Issue.objects.filter(project__in=projects)


def _item(user, issue_id):
    item = _items(user.id).select_related("project").filter(id=issue_id).first()
    if not item:
        raise NotFound()
    return item


def _locked_until(project_id):
    return TimeLock.objects.filter(project_id=project_id).values_list("locked_until", flat=True).first()


def _can_log(user_id, item):
    project = item.project
    return (
        project.is_time_tracking_enabled
        and project.archived_at is None
        and item.archived_at is None
        and access.can(user_id, PROJECT_TIME_LOG, {PROJECT: project.id})
    )


def _can_manage(user_id, project_id):
    return access.can(user_id, PROJECT_TIME_MANAGE, {PROJECT: project_id})


def _check_can_log(user_id, item):
    if not item.project.is_time_tracking_enabled:
        raise Conflict("time_tracking_off", message_key="time.time_tracking_off")
    if item.project.archived_at is not None or item.archived_at is not None:
        raise Conflict("archived", message_key="time.archived")
    if not access.can(user_id, PROJECT_TIME_LOG, {PROJECT: item.project_id}):
        raise Refused()


def _unlocked(project_id, *days):
    until = _locked_until(project_id)
    if until is not None and any(day <= until for day in days):
        raise Conflict("locked", {"locked_until": until.isoformat()}, message_key="time.locked")


def _utc(moment):
    return moment and moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def shape(entry, *, can_change):
    return {
        "id": str(entry.id),
        "item_id": str(entry.issue_id),
        "user_id": str(entry.user_id),
        "entry_date": entry.entry_date.isoformat(),
        "minutes": entry.minutes,
        "note": entry.note,
        "started_at": _utc(entry.started_at),
        "ended_at": _utc(entry.ended_at),
        "running": entry.running,
        "asks_time": entry.asks_time,
        "can_change": can_change,
    }


def _may_change(user_id, entry, *, can_log, can_manage, locked_until):
    mine = entry.user_id == user_id
    if not (can_manage or (mine and can_log)):
        return False
    return locked_until is None or entry.entry_date > locked_until


def item_time(user, issue_id):
    """What the item's Properties panel shows: the total, the newest entries, and what the caller may do."""
    item = _item(user, issue_id)
    settle(user_id=user.id)
    can_log = _can_log(user.id, item)
    can_manage = _can_manage(user.id, item.project_id)
    locked_until = _locked_until(item.project_id)
    rows = TimeEntry.objects.filter(issue=item)
    summary = rows.aggregate(total=Sum("minutes"))
    shown = rows.order_by("-entry_date", "-created_at")[:MOST_SHOWN]
    return {
        "on": item.project.is_time_tracking_enabled,
        "can_log": can_log,
        "can_manage": can_manage,
        "locked_until": locked_until and locked_until.isoformat(),
        "total_minutes": summary["total"] or 0,
        "count": rows.count(),
        "entries": [
            shape(
                row,
                can_change=_may_change(user.id, row, can_log=can_log, can_manage=can_manage, locked_until=locked_until),
            )
            for row in shown
        ],
    }


def _by_hand(user, given, *, partial=False):
    """`entry_date`, `minutes` and `note` as they may be saved. Only what was given, when `partial`."""
    given = given if isinstance(given, dict) else {}
    clean, wrong = {}, {}
    if "entry_date" in given or not partial:
        try:
            day = date.fromisoformat(str(given.get("entry_date")))
        except ValueError:
            wrong["entry_date"] = ["invalid"]
        else:
            if day > _today(user):
                wrong["entry_date"] = ["in_future"]
            else:
                clean["entry_date"] = day
    if "minutes" in given or not partial:
        minutes = given.get("minutes")
        if not isinstance(minutes, int) or isinstance(minutes, bool):
            wrong["minutes"] = ["invalid"]
        elif not 1 <= minutes <= MOST_MINUTES:
            wrong["minutes"] = ["out_of_range"]
        else:
            clean["minutes"] = minutes
    if "note" in given or not partial:
        note = given.get("note") or ""
        if not isinstance(note, str):
            wrong["note"] = ["invalid"]
        elif len(note.strip()) > MOST_NOTE:
            wrong["note"] = ["too_long"]
        else:
            clean["note"] = note.strip()
    if wrong:
        raise Invalid("invalid_time", {"fields": wrong}, message_key="time.invalid_time")
    return clean


@transaction.atomic
def add(user, issue_id, given):
    """Time added by hand on one day (FR-25.1)."""
    item = _item(user, issue_id)
    _check_can_log(user.id, item)
    clean = _by_hand(user, given)
    _unlocked(item.project_id, clean["entry_date"])
    entry = TimeEntry.objects.create(issue=item, user=user, **clean)
    return shape(entry, can_change=True)


def _note(given):
    note = (given if isinstance(given, dict) else {}).get("note")
    if note is None:
        return None
    if not isinstance(note, str) or len(note.strip()) > MOST_NOTE:
        raise Invalid("invalid_time", {"fields": {"note": ["too_long"]}}, message_key="time.invalid_time")
    return note.strip()


def _finish(entry, at):
    entry.ended_at = at
    entry.minutes = max(1, round((at - entry.started_at).total_seconds() / 60))


@transaction.atomic
def start(user, issue_id, given=None):
    """Start a timer on the item. A timer that runs elsewhere is stopped first, and returned as `stopped`."""
    item = _item(user, issue_id)
    _check_can_log(user.id, item)
    note = _note(given) or ""
    now = timezone.now()
    day = now.astimezone(_zone(user)).date()
    _unlocked(item.project_id, day)
    settle(user_id=user.id, now=now)
    stopped = None
    running = TimeEntry.objects.select_for_update().filter(RUNNING, user=user).first()
    if running:
        _finish(running, now)
        running.save(update_fields=["ended_at", "minutes", "updated_at"])
        stopped = shape(running, can_change=True)
    try:
        with transaction.atomic():
            entry = TimeEntry.objects.create(issue=item, user=user, started_at=now, entry_date=day, note=note)
    except IntegrityError:
        # Another start of the same person won the race.
        raise Conflict("timer_running", message_key="time.timer_running") from None
    return {"entry": shape(entry, can_change=False), "stopped": stopped}


def _brief(item):
    return {
        "id": str(item.id),
        "name": item.name,
        "project_id": str(item.project_id),
        "project_identifier": item.project.identifier,
        "sequence_id": item.sequence_id,
    }


def timer(user):
    """The caller's running timer, the timers that were stopped after 12 hours and wait for the right time, and
    whether the caller logs time at all."""
    settle(user_id=user.id)
    mine = TimeEntry.objects.filter(user=user)
    running = mine.filter(RUNNING).first()
    asks = list(mine.filter(asks_time=True).order_by("-started_at")[:MOST_ASKED])
    open_items = {
        item.id: item
        for item in _items(user.id)
        .select_related("project")
        .filter(id__in={row.issue_id for row in [running, *asks] if row})
    }

    def with_item(row):
        item = open_items.get(row.issue_id)
        # An item the person can no longer open keeps its time and loses its name.
        return shape(row, can_change=item is not None) | {"item": item and _brief(item)}

    def may_fix(row):
        item = open_items.get(row.issue_id)
        if item is None or not _can_log(user.id, item):
            return False
        until = _locked_until(item.project_id)
        return until is None or row.entry_date > until

    # A timer that the person can no longer correct keeps its 12 hours and asks nothing, so the question does not
    # come back each time the app opens.
    return {
        "running": running and with_item(running),
        "asks": [with_item(row) for row in asks if may_fix(row)],
        "can_log": _logs_somewhere(user.id) or mine.exists(),
    }


def _logs_somewhere(user_id):
    """Whether the person may log time in some project now, which gives them the tab "Time" of Your work."""
    projects, _ = access.readable(user_id)
    logging = [place[PROJECT] for place in access.places_with(user_id, PROJECT_TIME_LOG) if PROJECT in place]
    return projects.filter(id__in=logging, is_time_tracking_enabled=True, archived_at__isnull=True).exists()


@transaction.atomic
def stop(user, given=None):
    """Stop the caller's running timer. Its note may be given now."""
    note = _note(given)
    settle(user_id=user.id)
    entry = TimeEntry.objects.select_for_update().filter(RUNNING, user=user).first()
    if not entry:
        raise NotFound()
    _finish(entry, timezone.now())
    if note is not None:
        entry.note = note
    entry.save(update_fields=["ended_at", "minutes", "note", "updated_at"])
    return shape(entry, can_change=True)


def settle(*, user_id=None, now=None):
    """Stop every timer that has run for 12 hours, at 12 hours, and mark it so that its person is asked. Returns how
    many were stopped. A timer that another call holds is left to that call."""
    now = now or timezone.now()
    rows = TimeEntry.objects.filter(RUNNING, started_at__lte=now - LIMIT)
    if user_id is not None:
        rows = rows.filter(user_id=user_id)
    stopped = 0
    for entry_id in list(rows.values_list("id", flat=True)):
        with transaction.atomic():
            entry = TimeEntry.objects.select_for_update(skip_locked=True).filter(RUNNING, id=entry_id).first()
            if entry and entry.started_at <= now - LIMIT:
                stopped += _settle_one(entry)
    return stopped


def _settle_one(entry):
    entry.ended_at = entry.started_at + LIMIT
    entry.minutes = int(LIMIT.total_seconds() // 60)
    entry.asks_time = True
    entry.save(update_fields=["ended_at", "minutes", "asks_time", "updated_at"])
    return 1


def _entry(user, entry_id):
    entry = (
        TimeEntry.objects.select_for_update(of=("self",))
        .select_related("issue__project")
        .filter(id=entry_id, issue__in=_items(user.id))
        .first()
    )
    if not entry:
        raise NotFound()
    return entry


def _check_may_change(user, entry):
    item = entry.issue
    if entry.user_id == user.id:
        _check_can_log(user.id, item)
    elif not _can_manage(user.id, item.project_id):
        raise Refused()
    elif not item.project.is_time_tracking_enabled:
        raise Conflict("time_tracking_off", message_key="time.time_tracking_off")


def _record(action, user, entry, before, after):
    audit.record(
        action,
        actor=user,
        target_id=entry.issue_id,
        target_ref=f"{entry.issue.project.identifier}-{entry.issue.sequence_id}",
        project_id=entry.issue.project_id,
        before=before,
        after=after,
    )


def _facts(entry):
    return {"user_id": str(entry.user_id), "entry_date": entry.entry_date.isoformat(), "minutes": entry.minutes}


@transaction.atomic
def change(user, entry_id, given):
    """Change the day, the minutes or the note of an entry that has stopped (FR-25.4)."""
    entry = _entry(user, entry_id)
    _check_may_change(user, entry)
    if entry.running:
        raise Conflict("running", message_key="time.running")
    clean = _by_hand(user, given, partial=True)
    _unlocked(entry.issue.project_id, entry.entry_date, clean.get("entry_date", entry.entry_date))
    before = _facts(entry)
    for name, value in clean.items():
        setattr(entry, name, value)
    if entry.user_id == user.id:
        entry.asks_time = False
    else:
        after = _facts(entry)
        if after != before:
            _record(CHANGED, user, entry, before, after)
    entry.save()
    return shape(entry, can_change=True)


@transaction.atomic
def delete(user, entry_id):
    """Delete an entry. A person may throw away their own running timer this way."""
    entry = _entry(user, entry_id)
    _check_may_change(user, entry)
    _unlocked(entry.issue.project_id, entry.entry_date)
    if entry.user_id != user.id:
        _record(DELETED, user, entry, _facts(entry), None)
    entry.delete()


def week_start(user, day):
    """The first day of the week that holds `day`, as the person's profile starts weeks (Plane: 0 is Sunday)."""
    first = Profile.objects.filter(user=user).values_list("start_of_the_week", flat=True).first() or 0
    python_first = (first - 1) % 7
    return day - timedelta(days=(day.weekday() - python_first) % 7)


def week(user, start=None):
    """The caller's own time on seven days from `start`, by item (FR-25.3)."""
    settle(user_id=user.id)
    if start is None:
        start = week_start(user, _today(user))
    elif not isinstance(start, date):
        try:
            start = date.fromisoformat(str(start))
        except ValueError:
            raise Invalid("invalid_time", {"fields": {"start": ["invalid"]}}, message_key="time.invalid_time") from None
    days = [start + timedelta(days=offset) for offset in range(7)]
    rows = TimeEntry.objects.filter(user=user, entry_date__range=(days[0], days[-1]))
    by_item = {}
    sums = (
        rows.values("issue_id", "entry_date").annotate(sum=Sum("minutes")).values_list("issue_id", "entry_date", "sum")
    )
    for issue_id, day, minutes in sums:
        by_item.setdefault(issue_id, [0] * 7)[(day - start).days] += minutes
    running = rows.filter(RUNNING).values_list("issue_id", flat=True).first()
    if running is not None:
        by_item.setdefault(running, [0] * 7)
    open_items = {item.id: item for item in _items(user.id).select_related("project").filter(id__in=by_item)}
    shown, hidden = [], [0] * 7
    for issue_id, minutes in by_item.items():
        item = open_items.get(issue_id)
        if item is None:
            # The person's own time on items they can no longer open: one row, with no names.
            hidden = [a + b for a, b in zip(hidden, minutes, strict=True)]
            continue
        shown.append({"item": _brief(item), "minutes": minutes, "total": sum(minutes), "running": issue_id == running})
    shown.sort(key=lambda row: (row["item"]["project_identifier"], row["item"]["sequence_id"]))
    if any(hidden):
        shown.append({"item": None, "minutes": hidden, "total": sum(hidden), "running": False})
    totals = [sum(row["minutes"][index] for row in shown) for index in range(7)]
    return {
        "start": start.isoformat(),
        "days": [day.isoformat() for day in days],
        "today": _today(user).isoformat(),
        "rows": shown,
        "totals": totals,
        "total": sum(totals),
    }


def _project(user, project_id):
    """A project that the person reads. Any other, a department's queue among them, looks like none (FR-04.6)."""
    projects, _ = access.readable(user.id)
    project = projects.filter(id=project_id).first()
    if not project:
        raise NotFound()
    return project


def lock_of(user, project_id):
    project = _project(user, project_id)
    until = _locked_until(project.id)
    return {"locked_until": until and until.isoformat(), "can_manage": _can_manage(user.id, project.id)}


@transaction.atomic
def set_lock(user, project_id, given):
    """Lock the project's entries up to a past day, or unlock them with `null` (FR-25.4)."""
    project = _project(user, project_id)
    if not _can_manage(user.id, project.id):
        raise Refused()
    value = (given if isinstance(given, dict) else {}).get("locked_until")
    until = None
    if value is not None:
        try:
            until = date.fromisoformat(str(value))
        except ValueError:
            raise Invalid(
                "invalid_time", {"fields": {"locked_until": ["invalid"]}}, message_key="time.invalid_time"
            ) from None
        if until > _today(user):
            raise Invalid("invalid_time", {"fields": {"locked_until": ["in_future"]}}, message_key="time.invalid_time")
    row = TimeLock.objects.select_for_update().filter(project_id=project_id).first()
    before = row and row.locked_until
    if before == until:
        return lock_of(user, project_id)
    if until is None:
        row.delete()
    elif row:
        row.locked_until, row.set_by = until, user
        row.save()
    else:
        TimeLock.objects.create(project_id=project_id, locked_until=until, set_by=user)
    audit.record(
        LOCKED,
        actor=user,
        target_id=project_id,
        target_ref=project.identifier,
        project_id=project_id,
        before={"locked_until": before and before.isoformat()},
        after={"locked_until": until and until.isoformat()},
    )
    return lock_of(user, project_id)


def queue():
    """Queue the upkeep unless one already waits."""
    return jobs.enqueue(KIND, {}, dedupe_key=KIND)


@jobs.handler(KIND)
def tick(payload):
    settle()
