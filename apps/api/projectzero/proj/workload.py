# SPDX-License-Identifier: AGPL-3.0-only

"""Who has how much to do, day by day, against the hours they have.

- Planned is what is left of an estimate: the estimate minus the time that anybody logged. It is spread evenly over the
  working days from today, or from a later start date, to the due date, and evenly among the assignees. Late work is
  all planned for today.
- Available is the organization's working hours of a day times the person's own share, without holidays and leave.
- A viewer sees themselves and the people they answer for: those of the departments and teams they manage, and the
  members of the projects they manage. A place only narrows the people. Their work counts wherever it is, because a day
  that is full elsewhere is not free here.
- Work in a project that the viewer cannot open is a number of hours, `other`, and nothing more.
"""

import json
from collections import defaultdict
from datetime import date, timedelta
from functools import cached_property, partial
from uuid import UUID

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models import Count, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from projectzero.core import calendar as work_calendar
from projectzero.core import i18n, zones
from projectzero.core.errors import Conflict, Invalid, NotFound
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import DEPARTMENT, DEPT_MEMBERS_MANAGE, PROJECT, PROJECT_MANAGE
from projectzero.items import effort, formulas, status_sets
from projectzero.org import access, capacity, leave, people, teams
from projectzero.org.access import places
from projectzero.org.models import Department, DepartmentMember, Team, TeamMember
from projectzero.proj import schedule
from projectzero.proj.time_models import TimeEntry
from plane.app.serializers import IssueCreateSerializer
from plane.bgtasks.issue_activities_task import issue_activity
from plane.db.models import Issue, IssueAssignee, ProjectMember
from plane.utils.host import base_host

TEAM = "team"
MEMBER = 15
PEOPLE_A_PAGE = 100
TASKS_A_PAGE = 50
# The days of one period, by what a column is.
SHOWN = {"day": 14, "week": 8 * 7}
_DAY = timedelta(days=1)


class Clock:
    """The organization's working days. Those from `first` to `last` are listed, and others only counted, because a due
    date can be thousands of years away."""

    def __init__(self, today, first, last):
        self.today = today
        self.week = formulas.working_calendar()
        self.minutes = work_calendar.minutes_by_weekday()
        days = (first + _DAY * number for number in range((last - first).days + 1))
        self.days = [day for day in days if day >= today and self.week.is_working_day(day)]


def spread(start, due, minutes, clock):
    """`(days that the clock lists, minutes on each)` for what is left of an estimate."""
    if due <= clock.today:
        return [clock.today], minutes
    begin = min(max(start or clock.today, clock.today), due)
    count = clock.week.working_days_between(begin, due)
    if not count:
        return [due], minutes
    return [day for day in clock.days if begin <= day <= due], minutes / count


class Window:
    """The days of one period, in cells of a day or a week. The first period begins today, or with this week."""

    def __init__(self, today, by, period, week_starts):
        first = today - _DAY * ((today.weekday() - week_starts) % 7) if by == "week" else today
        self.first = first + _DAY * SHOWN[by] * period
        self.last = self.first + _DAY * (SHOWN[by] - 1)
        self.step = 7 if by == "week" else 1
        self.cells = [self.first + _DAY * at for at in range(0, SHOWN[by], self.step)]

    def cell(self, day):
        """The number of the cell that holds a day, None outside."""
        return (day - self.first).days // self.step if self.first <= day <= self.last else None


class Viewer:
    def __init__(self, user_id):
        self.id = user_id

    @cached_property
    def departments(self):
        return [place[DEPARTMENT] for place in access.places_with(self.id, DEPT_MEMBERS_MANAGE)]

    @cached_property
    def teams(self):
        return teams.which(self.id, teams.CHOOSE_MEMBERS)

    @cached_property
    def projects(self):
        managed = [place[PROJECT] for place in access.places_with(self.id, PROJECT_MANAGE)]
        return places.projects().filter(id__in=managed, archived_at=None)

    @cached_property
    def readable(self):
        return set(access.readable(self.id)[0].values_list("id", flat=True))

    @property
    def people(self):
        return people.active().filter(
            Q(id=self.id)
            | Q(id__in=_inside(DEPARTMENT, self.departments))
            | Q(id__in=_inside(TEAM, self.teams))
            | Q(id__in=_inside(PROJECT, self.projects))
        )

    def listed(self, chosen):
        """The people of every place in `chosen`, `{kind: id}`. A place that the viewer does not manage narrows to
        nobody they could not see before, and one that they cannot open does not exist."""
        rows = self.people
        for kind, id in chosen.items():
            known = {
                DEPARTMENT: lambda id: id in self.departments,
                TEAM: lambda id: self.teams.filter(id=id).exists(),
                PROJECT: lambda id: id in self.readable,
            }
            if not known[kind](id):
                raise NotFound()
            rows = rows.filter(id__in=_inside(kind, [id]))
        return rows.order_by("display_name", "id")


def _inside(kind, ids):
    if kind == DEPARTMENT:
        return DepartmentMember.objects.filter(department__in=ids).values("user")
    if kind == TEAM:
        return TeamMember.objects.filter(team__in=ids).values("user")
    return ProjectMember.objects.filter(project__in=ids, is_active=True, role__gte=MEMBER).values("member")


def choices(user):
    """What the filters offer: the places whose people the viewer answers for."""
    viewer, locale = Viewer(user.id), i18n.locale_of(user)

    def named(rows):
        return [{"id": row.id, "label": row.label} for row in rows.labelled(locale)]

    return {
        "departments": named(Department.objects.filter(id__in=viewer.departments)),
        "teams": named(Team.objects.filter(id__in=viewer.teams.values("id"))),
        "projects": [
            {"id": id, "label": name} for id, name in viewer.projects.order_by("name").values_list("id", "name")
        ],
    }


def _open_work(person_ids):
    """Every open work item of these people, one row for each assignment. Requests have no estimate and are not
    here."""
    items = Issue.issue_objects.filter(project__in=places.projects()).exclude(state__group__in=status_sets.FINISHED)
    logged = TimeEntry.finished().filter(issue_id=OuterRef("issue_id")).order_by().values("issue_id")
    together = IssueAssignee.objects.filter(issue_id=OuterRef("issue_id")).order_by().values("issue_id")
    return IssueAssignee.objects.filter(assignee__in=person_ids, issue__in=items).annotate(
        home=F("issue__project_id"),
        start=F("issue__start_date"),
        due=F("issue__target_date"),
        estimate=F("issue__pz_effort__minutes"),
        logged=Coalesce(Subquery(logged.annotate(sum=Sum("minutes")).values("sum")), 0),
        together=Subquery(together.annotate(count=Count("id")).values("count")),
    )


def _planned(rows):
    """Those that take time on some day."""
    return rows.exclude(due=None).filter(estimate__gt=F("logged"))


def _share(row):
    return (row.estimate - row.logged) / row.together


def read(user, by, period, chosen, page):
    """The table of one period, 0 being the one that begins now: today where the organization is and not where the
    person is, so that everybody sees the same."""
    viewer, today = Viewer(user.id), zones.today()
    window = Window(today, by, period, OrgSettings.get().week_starts)
    clock = Clock(today, window.first, window.last)
    rows = viewer.listed(chosen)
    count, shown = rows.count(), list(rows[page * PEOPLE_A_PAGE : (page + 1) * PEOPLE_A_PAGE])
    ids = [person.id for person in shown]
    settable = set(capacity.may_set(user.id).filter(id__in=ids).values_list("id", flat=True))
    hours = capacity.of(ids)
    free = _available(ids, hours, window, clock)
    work = _open_work(ids)
    load = {True: defaultdict(float), False: defaultdict(float)}
    for row in _planned(work).filter(Q(start=None) | Q(start__lte=window.last)):
        days, minutes = spread(row.start, row.due, _share(row), clock)
        known = row.home in viewer.readable
        for day in days:
            if (at := window.cell(day)) is not None:
                load[known][row.assignee_id, at] += minutes
    missing = {
        what: dict(
            _missing(work, what, viewer, chosen)
            .order_by()
            .values("assignee_id")
            .annotate(count=Count("id"))
            .values_list("assignee_id", "count")
        )
        for what in ("dates", "estimate")
    }
    return {
        "from": window.first,
        "to": window.last,
        "today": clock.today,
        "minutes_a_week": sum(clock.minutes),
        "count": count,
        "next": page + 1 if count > (page + 1) * PEOPLE_A_PAGE else None,
        "people": [
            {
                "person": {"id": person.id, "display_name": person.display_name},
                "hours_per_week": _number(capacity.on(hours.get(person.id, ()), clock.today)),
                "can_set_hours": person.id in settable,
                "cells": [
                    {
                        "date": day,
                        "available": round(free[person.id, at]),
                        "planned": round(load[True][person.id, at]),
                        "other": round(load[False][person.id, at]),
                    }
                    for at, day in enumerate(window.cells)
                ],
                "undated": missing["dates"].get(person.id, 0),
                "unestimated": missing["estimate"].get(person.id, 0),
            }
            for person in shown
        ],
    }


def _number(value):
    return None if value is None else float(value)


def _available(person_ids, hours, window, clock):
    """`{(person id, cell): minutes}`, of which the days that have passed give none: nothing is planned on them."""
    found, a_week = defaultdict(float), sum(clock.minutes)
    away = leave.days_of(person_ids, window.first, window.last)
    for day in clock.days:
        minutes, cell = clock.minutes[day.weekday()], window.cell(day)
        for id in person_ids:
            if day in away[id]:
                continue
            own = capacity.on(hours.get(id, ()), day)
            share = 1 if own is None or not a_week else float(own) * 60 / a_week
            found[id, cell] += minutes * share
    return found


def _missing(work, what, viewer, chosen):
    """Assignments that no cell can show, only of projects that the viewer opens: a number of hidden ones would tell
    of them."""
    rows = work.filter(home__in=viewer.readable)
    if PROJECT in chosen:
        rows = rows.filter(home=chosen[PROJECT])
    return rows.filter(due=None) if what == "dates" else rows.filter(estimate=None)


def cell(user, person_id, first, last, chosen):
    """The work behind one cell: the items that the viewer can open, each with its minutes here, and the hours of the
    others together."""
    if not 0 <= (last - first).days < 7:
        raise _invalid_period()
    viewer, clock = Viewer(user.id), Clock(zones.today(), first, last)
    if not viewer.listed(chosen).filter(id=person_id).exists():
        raise NotFound()
    here, other = {}, 0
    for row in _planned(_open_work([person_id])):
        days, minutes = spread(row.start, row.due, _share(row), clock)
        amount = minutes * sum(first <= day <= last for day in days)
        if not amount:
            continue
        if row.home in viewer.readable:
            here[row.issue_id] = amount
        else:
            other += amount
    tasks = _tasks(user, here)
    for task in tasks:
        task["minutes"] = round(here[task["id"]])
    return {"tasks": sorted(tasks, key=lambda task: -task["minutes"]), "other": round(other)}


def missing(user, what, chosen, page):
    """The work of the listed people that no cell shows, because its estimate or its due date is not there."""
    viewer = Viewer(user.id)
    rows = _missing(_open_work(viewer.listed(chosen).values("id")), what, viewer, chosen)
    ids = rows.order_by().values("issue_id").distinct()
    found = Issue.issue_objects.filter(id__in=ids).order_by("project__name", "sequence_id").values_list("id", flat=True)
    shown = list(found[page * TASKS_A_PAGE : (page + 1) * TASKS_A_PAGE + 1])
    tasks = {task["id"]: task for task in _tasks(user, shown[:TASKS_A_PAGE])}
    return {
        "tasks": [tasks[id] for id in shown[:TASKS_A_PAGE] if id in tasks],
        "count": found.count(),
        "next": page + 1 if len(shown) > TASKS_A_PAGE else None,
    }


def _tasks(user, ids):
    """What a row shows of a work item. `schedule.items_of` leaves out what the person cannot open."""
    found = list(schedule.items_of(user).filter(pk__in=list(ids)[: effort.MOST_READ]).select_related("project"))
    times = effort.read(user.id, [item.id for item in found])["items"]
    people_of = defaultdict(list)
    for issue_id, person_id in IssueAssignee.objects.filter(issue__in=found).values_list("issue_id", "assignee_id"):
        people_of[issue_id].append(person_id)
    return [
        {
            "id": item.id,
            "name": item.name,
            "project_id": item.project_id,
            "project_identifier": item.project.identifier,
            "sequence_id": item.sequence_id,
            "start_date": item.start_date,
            "target_date": item.target_date,
            "assignees": people_of[item.id],
            "can_change": item.writable,
            **times[str(item.id)],
        }
        for item in found
    ]


@transaction.atomic
def change(user, issue_id, wanted, previous):
    """Gives a work item to somebody else or moves it to other days, as a drag does and the way back from it. Refused
    when anybody changed it since it was read."""
    item = schedule.required(schedule.items_of(user).select_for_update(of=("self",)), [issue_id])[issue_id]
    before = {
        "assignee_ids": sorted(IssueAssignee.objects.filter(issue=item).values_list("assignee_id", flat=True)),
        "start_date": item.start_date,
        "target_date": item.target_date,
    }
    for plan in (wanted, previous):
        plan["assignee_ids"] = sorted(set(plan["assignee_ids"]))
    if before != previous:
        raise Conflict("stale", message_key="workload.stale")
    data = {key: value for key, value in wanted.items() if value != before[key]}
    if data:
        serializer = IssueCreateSerializer(item, data=data, partial=True, context={"project_id": item.project_id})
        serializer.is_valid(raise_exception=True)
        kept = serializer.validated_data.get("assignee_ids", ())
        if len(kept) != len(data.get("assignee_ids", ())):
            raise Invalid("cannot_be_assigned", message_key="workload.cannot_be_assigned")
        serializer.save()
        transaction.on_commit(
            partial(
                issue_activity.delay,
                type="issue.activity.updated",
                requested_data=json.dumps(data, cls=DjangoJSONEncoder),
                actor_id=str(user.id),
                issue_id=str(item.pk),
                project_id=str(item.project_id),
                current_instance=json.dumps({key: before[key] for key in data}, cls=DjangoJSONEncoder),
                epoch=int(timezone.now().timestamp()),
                notification=True,
                origin=base_host(None, is_app=True),
            ),
            robust=True,
        )
    return _tasks(user, [item.pk])[0]


def place_of(given):
    """`{kind: id}` of `project:<id>`, `team:<id>` or `department:<id>`, several with a comma between them."""
    chosen = {}
    for part in filter(None, (given or "").split(",")):
        kind, _, id = part.partition(":")
        try:
            if kind not in (PROJECT, TEAM, DEPARTMENT) or kind in chosen:
                raise ValueError(kind)
            chosen[kind] = UUID(id)
        except ValueError:
            raise NotFound() from None
    return chosen


def day_of(text):
    try:
        return date.fromisoformat(text or "")
    except ValueError:
        raise _invalid_period() from None


def _invalid_period():
    return Invalid("invalid_period", message_key="workload.invalid_period")
