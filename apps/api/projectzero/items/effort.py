# SPDX-License-Identifier: AGPL-3.0-only

"""How long a work item should take, beside the time that was logged on it.

It is kept in minutes. People read and write it as "4h" or "1d 2h", where one day is the usual working day of the
organization's calendar, so a changed calendar changes how an estimate reads and never what it is.
"""

import re

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from projectzero.core import calendar
from projectzero.core.errors import Invalid
from projectzero.items import formulas, team_work
from projectzero.items.effort_models import Effort
from projectzero.org import access
from projectzero.proj.time_models import TimeEntry
from plane.db.models import Issue, IssueActivity

MOST_MINUTES = 10_000 * 60
MOST_READ = 500

_UNITS = {
    "d": ("d", "day", "days", "ي", "يوم", "يومان", "يومين", "أيام", "ايام"),
    "h": ("h", "hr", "hrs", "hour", "hours", "س", "ساعة", "ساعتان", "ساعتين", "ساعات"),
    "m": ("m", "min", "mins", "minute", "minutes", "د", "دقيقة", "دقيقتان", "دقيقتين", "دقائق"),
}
_UNIT = {word: unit for unit, words in _UNITS.items() for word in words}
_PART = re.compile(r"(\d+(?:[.,٫]\d+)?)\s*([^\W\d_]*)")


def parse(text, a_day=None):
    """The minutes of "4h", "1d 2h", "90 min" or, without a unit, of a number of hours. None when it is none of them.
    0 takes the estimate away. `a_day` spares asking the calendar again for every row."""
    text = str(text).strip().lower()
    found = list(_PART.finditer(text))
    if not found or _PART.sub("", text).strip(" ،,و"):
        return None
    minutes = 0
    for part in found:
        unit = _UNIT.get(part[2]) if part[2] else "h" if len(found) == 1 else None
        if unit is None:
            return None
        if unit == "d" and a_day is None:
            a_day = calendar.minutes_a_day()
        minutes += float(part[1].replace(",", ".").replace("٫", ".")) * {"d": a_day, "h": 60, "m": 1}[unit]
    return round(minutes) if minutes <= MOST_MINUTES else None


def logged(issue_ids):
    """`{issue id: minutes}` that anybody has logged. An open timer counts when it stops."""
    rows = TimeEntry.finished().filter(issue_id__in=issue_ids).order_by().values("issue_id")
    return dict(rows.annotate(sum=Sum("minutes")).values_list("issue_id", "sum"))


def estimated(issue_ids):
    return dict(Effort.objects.filter(issue_id__in=issue_ids).values_list("issue_id", "minutes"))


def read(user_id, issue_ids):
    """The estimate and the logged time of those that the person may open in a project. The others are left out."""
    projects, _ = access.readable(user_id)
    ids = list(Issue.objects.filter(project__in=projects, id__in=issue_ids[:MOST_READ]).values_list("id", flat=True))
    estimates, times = estimated(ids), logged(ids)
    return {
        "minutes_a_day": calendar.minutes_a_day(),
        "items": {str(id): {"estimate": estimates.get(id), "logged": times.get(id, 0)} for id in ids},
    }


@transaction.atomic
def change(user, issue_id, minutes):
    """`minutes` None takes the estimate away."""
    item = team_work.task(user, issue_id, writing=True)
    put(user, item, minutes)
    return read(user.id, [item.id])["items"][str(item.id)]


def put(actor, issue, minutes, *, history=True):
    """After the permission check, inside a transaction. New work items say nothing about it in their history."""
    minutes = minutes or None
    if minutes is not None and not 0 < minutes <= MOST_MINUTES:
        raise Invalid("invalid_effort", {"most": MOST_MINUTES}, message_key="effort.out_of_range")
    before = Effort.objects.filter(issue=issue).values_list("minutes", flat=True).first()
    if before == minutes:
        return
    if minutes is None:
        Effort.objects.filter(issue=issue).delete()
    else:
        Effort.objects.update_or_create(issue=issue, defaults={"minutes": minutes})
    if history:
        IssueActivity.objects.create(
            project_id=issue.project_id,
            issue=issue,
            actor=actor,
            verb="updated",
            field="effort",
            old_value=before,
            new_value=minutes,
            epoch=timezone.now().timestamp(),
        )
    formulas.time_changed(issue.id, "estimated_time")
