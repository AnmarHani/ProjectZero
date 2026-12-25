# SPDX-License-Identifier: AGPL-3.0-only

"""Time logged on work items, with a timer or by hand, the person's week and locked periods.

- Time is logged on a work item of a project whose switch "Time tracking" (Plane's `is_time_tracking_enabled`) is on,
  by a person who can open the item and holds `project.time.log` there. An item lent by emergency access
  and an item in a project closed to the person look like an item that does not exist, as for Meetings.
- Whoever can open the item sees its entries, like its comments. A person's week holds only their own.
- People change and delete their own entries; holders of `project.time.manage` change and delete anybody's. Nobody
  touches an entry on or before the project's locked date. A manager's change to someone else's entry and every change
  of the lock are in the audit log, with IDs, days and minutes only: never the note.
- On a request, those who resolve requests of its type log time and see it. Whoever sent it never does, whatever else
  they are.
- One open timer per person and work item. Each stops after 12 hours of active work, excluding pauses.
"""

from datetime import UTC, date, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import IntegrityError, transaction
from django.db.models import Exists, F, OuterRef, Q, Sum
from django.utils import timezone

from projectzero.core import audit, by_token, hooks, jobs
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import PROJECT, PROJECT_TIME_LOG, PROJECT_TIME_MANAGE
from projectzero.items import formulas
from projectzero.org import access
from projectzero.org.models import Department
from projectzero.proj import department_rates
from projectzero.proj.time_models import OPEN, TimeEntry, TimeLock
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

RUNNING = OPEN & Q(paused_at__isnull=True)


def _zone(user):
    try:
        return ZoneInfo(user.user_timezone or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _today(user):
    return timezone.now().astimezone(_zone(user)).date()


def _requests(user_id):
    return hooks.call("requests_to_log_time_on", user_id, default=Issue.objects.none())


def _items(user_id):
    """The work items that the person may open in a project, as `meetings.read_for` has them, and the requests that
    they may work on."""
    projects, _ = access.readable(user_id)
    queue = Department.objects.filter(queue_project=OuterRef("project_id"))
    return Issue.objects.filter(Q(project__in=projects) | Q(id__in=_requests(user_id))).annotate(
        is_request=Exists(queue)
    )


def _item(user, issue_id, *, lock_project=False):
    items = _items(user.id).select_related("project")
    if lock_project:
        # Serialize starts with set_lock even when this project has no TimeLock row yet.
        items = items.select_for_update(of=("project",), no_key=True)
    item = items.filter(id=issue_id).first()
    if not item:
        raise NotFound()
    return item


def _locked_until(project_id):
    return TimeLock.objects.filter(project_id=project_id).values_list("locked_until", flat=True).first()


def _can_log(user, item):
    if user.is_bot:
        return False
    if item.is_request:
        return True
    project = item.project
    return (
        project.is_time_tracking_enabled
        and project.archived_at is None
        and item.archived_at is None
        and access.can(user.id, PROJECT_TIME_LOG, {PROJECT: project.id})
    )


def _can_manage(user_id, project_id):
    return access.can(user_id, PROJECT_TIME_MANAGE, {PROJECT: project_id})


def _check_can_log(user, item):
    if user.is_bot:
        # The reports would count a program among the people.
        raise Refused("people_only", message_key="time.people_only")
    if item.is_request:
        return
    if not item.project.is_time_tracking_enabled:
        raise Conflict("time_tracking_off", message_key="time.time_tracking_off")
    if item.project.archived_at is not None or item.archived_at is not None:
        raise Conflict("archived", message_key="time.archived")
    if not access.can(user.id, PROJECT_TIME_LOG, {PROJECT: item.project_id}):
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
        "paused_at": _utc(entry.paused_at),
        "paused_seconds": entry.paused_duration.total_seconds(),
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
    can_log = _can_log(user, item)
    can_manage = _can_manage(user.id, item.project_id)
    locked_until = _locked_until(item.project_id)
    rows = TimeEntry.objects.filter(issue=item)
    summary = rows.aggregate(total=Sum("minutes"))
    shown = rows.alias(is_open_timer=OPEN).order_by("-is_open_timer", "-entry_date", "-created_at")[:MOST_SHOWN]
    return {
        "on": item.is_request or item.project.is_time_tracking_enabled,
        "cost": department_rates.cost(user.id, item.project_id, summary["total"] or 0) if item.is_request else None,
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
    """Time added by hand on one day."""
    item = _item(user, issue_id)
    _check_can_log(user, item)
    clean = _by_hand(user, given)
    _unlocked(item.project_id, clean["entry_date"])
    entry = TimeEntry.objects.create(issue=item, user=user, **clean)
    formulas.time_changed(item.id)
    return shape(entry, can_change=True)


def _note(given):
    note = (given if isinstance(given, dict) else {}).get("note")
    if note is None:
        return None
    if not isinstance(note, str) or len(note.strip()) > MOST_NOTE:
        raise Invalid("invalid_time", {"fields": {"note": ["too_long"]}}, message_key="time.invalid_time")
    return note.strip()


def _resume(entry, now):
    if entry.paused_at is not None:
        entry.paused_duration += max(now - entry.paused_at, timedelta())
        entry.paused_at = None


def _finish(entry, now):
    # On a paused timer the final pause lasts until stop. Round the whole active duration just once.
    _resume(entry, now)
    deadline = entry.started_at + entry.paused_duration + LIMIT
    entry.ended_at = min(now, deadline)
    entry.asks_time = now >= deadline
    elapsed = entry.ended_at - entry.started_at - entry.paused_duration
    entry.minutes = max(1, round(elapsed.total_seconds() / 60))
    entry.save(update_fields=["ended_at", "paused_at", "paused_duration", "minutes", "asks_time", "note", "updated_at"])
    formulas.time_changed(entry.issue_id)


@transaction.atomic
def start(user, issue_id, given=None):
    """Start one timer for this item. Other items keep their own clocks."""
    item = _item(user, issue_id, lock_project=True)
    _check_can_log(user, item)
    note = _note(given) or ""
    now = timezone.now()
    day = now.astimezone(_zone(user)).date()
    _unlocked(item.project_id, day)
    settle(user_id=user.id, now=now)
    try:
        with transaction.atomic():
            entry = TimeEntry.objects.create(issue=item, user=user, started_at=now, entry_date=day, note=note)
    except IntegrityError as error:
        if getattr(getattr(error.__cause__, "diag", None), "constraint_name", None) != "pz_proj_time_one_open_per_item":
            raise
        raise Conflict("timer_running", message_key="time.timer_running") from None
    return {"entry": shape(entry, can_change=False), "stopped": None}


def _brief(item):
    # An access token for time alone learns how long, and not on what.
    named = by_token.allows("requests" if item.is_request else "work")
    return {
        "id": str(item.id),
        "name": item.name if named else None,
        "project_id": str(item.project_id),
        "project_identifier": item.project.identifier if named else None,
        "sequence_id": item.sequence_id if named else None,
    }


def timer(user):
    """All open timers and any corrections the caller can make after an automatic stop."""
    settle(user_id=user.id)
    mine = TimeEntry.objects.filter(user=user).annotate(project_id=F("issue__project_id"))
    timers = list(mine.filter(OPEN).order_by("started_at", "id"))
    asks = list(mine.filter(asks_time=True).order_by("-started_at")[:MOST_ASKED])
    entries = timers + asks
    open_items = {
        item.id: item
        for item in _items(user.id).select_related("project").filter(id__in={row.issue_id for row in entries})
    }
    locks = dict(
        TimeLock.objects.filter(project_id__in={row.project_id for row in entries}).values_list(
            "project_id", "locked_until"
        )
    )

    def with_item(row):
        item = open_items.get(row.issue_id)
        until = locks.get(row.project_id)
        unlocked = until is None or row.entry_date > until
        allowed = unlocked and item is not None and _can_log(user, item)
        # Losing access hides the item but the caller can still end their own timer.
        return shape(row, can_change=allowed) | {"item": item and _brief(item), "can_stop": row.is_open and unlocked}

    shown = [with_item(row) for row in timers]
    return {
        "timers": shown,
        "running": next((row for row in shown if row["running"]), None),
        "asks": [row for row in map(with_item, asks) if row["can_change"]],
        "can_log": _logs_somewhere(user.id) or mine.exists(),
    }


def _logs_somewhere(user_id):
    """Whether the person may log time in some project now, which gives them the tab "Time" of Your work."""
    if _requests(user_id).exists():
        return True
    projects, _ = access.readable(user_id)
    logging = [place[PROJECT] for place in access.places_with(user_id, PROJECT_TIME_LOG) if PROJECT in place]
    return projects.filter(id__in=logging, is_time_tracking_enabled=True, archived_at__isnull=True).exists()


def _open_timer(user, given, *, legacy_stop):
    rows = (
        TimeEntry.objects.select_for_update(of=("self",))
        .filter(OPEN, user=user)
        .annotate(project_id=F("issue__project_id"))
    )
    if given is None:
        given = {}
    if legacy_stop and isinstance(given, dict) and "entry_id" not in given:
        # A legacy caller can stop only a single unambiguous timer. Never select one at random.
        choices = list(rows.order_by("id")[:2])
        if len(choices) > 1:
            raise Conflict("choose_timer", message_key="time.choose_timer")
        if choices:
            return choices[0]
    else:
        try:
            entry_id = UUID(str(given["entry_id"]))
        except (TypeError, ValueError, KeyError):
            raise Invalid(
                "invalid_time", {"fields": {"entry_id": ["invalid"]}}, message_key="time.invalid_time"
            ) from None
        if entry := rows.filter(id=entry_id).first():
            return entry
    raise NotFound()


@transaction.atomic
def control(user, action, given):
    """Serialize transitions on the selected timer. Repeated pause or resume requests are harmless."""
    entry = _open_timer(user, given, legacy_stop=action == "stop")
    item = _items(user.id).select_related("project").filter(id=entry.issue_id).first()
    note = _note(given) if action == "stop" else None
    if item is None:
        if action != "stop" or note is not None:
            raise NotFound()
        # Keep a lock on a now-hidden project private.
        if TimeLock.objects.filter(project_id=entry.project_id, locked_until__gte=entry.entry_date).exists():
            raise NotFound()
    else:
        if action != "stop" or note is not None:
            _check_can_log(user, item)
        _unlocked(item.project_id, entry.entry_date)

    now = timezone.now()
    if action == "stop" or (entry.running and now >= entry.started_at + entry.paused_duration + LIMIT):
        if note is not None:
            entry.note = note
        _finish(entry, now)
    elif action == "pause" and entry.running:
        entry.paused_at = now
        entry.save(update_fields=["paused_at", "updated_at"])
    elif action == "resume" and not entry.running:
        _resume(entry, now)
        entry.save(update_fields=["paused_at", "paused_duration", "updated_at"])
    return shape(entry, can_change=item is not None and _can_log(user, item))


def settle(*, user_id=None, now=None):
    """Stop timers at 12 active hours. Recheck after locking in case another request paused or ended the timer."""
    now = now or timezone.now()
    rows = (
        TimeEntry.objects.filter(RUNNING)
        .alias(active_start=F("started_at") + F("paused_duration"))
        .filter(active_start__lte=now - LIMIT)
    )
    if user_id is not None:
        rows = rows.filter(user_id=user_id)
    stopped = 0
    for entry_id in list(rows.values_list("id", flat=True)):
        with transaction.atomic():
            entry = rows.select_for_update(skip_locked=True).filter(id=entry_id).first()
            if entry:
                _finish(entry, now)
                stopped += 1
    return stopped


def _entry(user, entry_id):
    entry = TimeEntry.objects.select_for_update(of=("self",)).filter(id=entry_id, issue__in=_items(user.id)).first()
    if not entry:
        raise NotFound()
    entry.issue = _item(user, entry.issue_id)
    return entry


def _check_may_change(user, entry):
    item = entry.issue
    if entry.user_id == user.id:
        _check_can_log(user, item)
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
    """Change the day, the minutes or the note of an entry that has stopped."""
    entry = _entry(user, entry_id)
    _check_may_change(user, entry)
    if entry.is_open:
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
    if entry.minutes != before["minutes"]:
        formulas.time_changed(entry.issue_id)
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
    if not entry.is_open:
        formulas.time_changed(entry.issue_id)


def week_start(user, day):
    """The first day of the week that holds `day`, as the person's profile starts weeks (Plane: 0 is Sunday)."""
    first = Profile.objects.filter(user=user).values_list("start_of_the_week", flat=True).first() or 0
    python_first = (first - 1) % 7
    return day - timedelta(days=(day.weekday() - python_first) % 7)


def week(user, start=None):
    """The caller's own time on seven days from `start`, by item."""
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
    running = set(rows.filter(OPEN).values_list("issue_id", flat=True))
    open_items = {item.id: item for item in _items(user.id).select_related("project").filter(id__in=by_item)}
    shown, hidden = [], [0] * 7
    for issue_id, minutes in by_item.items():
        item = open_items.get(issue_id)
        if item is None:
            # The person's own time on items they can no longer open: one row, with no names.
            hidden = [a + b for a, b in zip(hidden, minutes, strict=True)]
            continue
        shown.append({"item": _brief(item), "minutes": minutes, "total": sum(minutes), "running": issue_id in running})
    shown.sort(key=lambda row: (row["item"]["project_identifier"] or "", row["item"]["sequence_id"] or 0))
    hidden_open = bool(running.difference(open_items))
    if any(hidden) or hidden_open:
        shown.append({"item": None, "minutes": hidden, "total": sum(hidden), "running": hidden_open})
    totals = [sum(row["minutes"][index] for row in shown) for index in range(7)]
    return {
        "start": start.isoformat(),
        "days": [day.isoformat() for day in days],
        "today": _today(user).isoformat(),
        "rows": shown,
        "totals": totals,
        "total": sum(totals),
    }


def _project(user, project_id, *, lock=False):
    """A project that the person reads. Any other, a department's queue among them, looks like none."""
    projects, _ = access.readable(user.id)
    if lock:
        projects = projects.select_for_update(no_key=True)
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
    """Lock the project's entries up to a past day, or unlock them with `null`."""
    project = _project(user, project_id, lock=True)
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
    if (
        until is not None
        and TimeEntry.objects.filter(OPEN, issue__project_id=project_id, entry_date__lte=until).exists()
    ):
        raise Conflict("open_timers", message_key="time.open_timers")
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
