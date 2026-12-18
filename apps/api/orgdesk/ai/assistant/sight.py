# SPDX-License-Identifier: AGPL-3.0-only

"""The only door through which the assistant reads content, always as the person who asks and as it is at this moment.

Nobody learns here what the screens do not show them. What is closed to the person gives None, like what does not exist.
Emergency access counts for nothing. Requests, the counts of the overview and the audit log have no function here.
"""

from datetime import datetime, time, timedelta
from typing import NamedTuple
from uuid import UUID

from django.db.models import Count, Q
from django.utils import timezone

from orgdesk.ai import dates, states
from orgdesk.ai.clean import from_html
from orgdesk.core.permissions import PROJECT, PROJECT_ITEMS_WRITE, PROJECT_READ
from orgdesk.items import second_names
from orgdesk.items.personal_models import PersonalTask
from orgdesk.org import access
from orgdesk.org.workspace import the_workspace
from plane.db.models import Cycle, Issue, IssueComment, Label, Module, ProjectMember, State, StateGroup, Sticky

MOST_TITLES = 500
# The level in Plane from which on a person can have work items.
ASSIGNABLE = 15


class Own(NamedTuple):
    """A sticky or a personal task."""

    id: UUID
    text: str


class Project(NamedTuple):
    id: UUID
    name: str
    # In their order, as `states.match` takes them.
    states: list
    # As `names.match` takes them. The members are those who can have work items.
    labels: list
    members: list
    # How many people can read the project.
    members_count: int


class Item(NamedTuple):
    title: str
    description: str
    # The newest first, without those that have no text.
    comments: list


class Place(NamedTuple):
    name: str
    # The first and the last day, or None.
    period: tuple | None
    # {what is counted: how many}: `total`, each group of `states.GROUPS`, `late`, and for a period `finished`, `added`.
    counts: dict
    # (title, group of its state, whether it is late), the last changed first.
    items: list


# What belongs to the person alone


def stickies(user):
    """In the order of the Stickies page."""
    rows = Sticky.objects.filter(workspace=the_workspace(), owner=user).order_by("-sort_order", "-created_at")
    return [
        Own(id, _joined(name, from_html(html))) for id, name, html in rows.values_list("id", "name", "description_html")
    ]


def personal_tasks(user):
    """Those that are not done, in the order of their page."""
    rows = PersonalTask.objects.of(user.id).filter(done_at=None).order_by("due_on", "created_at")
    return [Own(id, _joined(title, notes)) for id, title, notes in rows.values_list("id", "title", "notes")]


def _joined(*parts):
    return "\n".join(part.strip() for part in parts if part and part.strip())


# Projects


def _projects(user):
    """Those that the person reads through a role. The queue of a department is none of them, and what is open through
    emergency access alone is left out."""
    projects, _ = access.readable(user.id)
    return projects.filter(archived_at=None)


def open_to_add(user):
    """{ID: name} of the projects in which the person may add work items."""
    held = [place[PROJECT] for place in access.places_with(user.id, PROJECT_ITEMS_WRITE)]
    return dict(_projects(user).filter(id__in=held).values_list("id", "name"))


def can_add(user, id):
    return id in open_to_add(user)


def can_add_anywhere(user):
    return bool(open_to_add(user))


def holds_anywhere(user, permission):
    """Whether the person holds the permission in at least one place."""
    return bool(access.places_with(user.id, permission))


def project(user, id):
    found = _projects(user).filter(id=id).first()
    if not found:
        return None
    members = ProjectMember.objects.filter(project=found, is_active=True, role__gte=ASSIGNABLE, member__is_active=True)
    people = members.values(
        "member_id", "member__display_name", "member__first_name", "member__last_name", "member__email"
    )
    return Project(
        id=found.id,
        name=found.name,
        states=_named("state", State.objects.filter(project=found).order_by("sequence"), "group", "default"),
        labels=_named("label", Label.objects.filter(project=found)),
        members=[
            {
                "id": person["member_id"],
                "display_name": person["member__display_name"],
                "first_name": person["member__first_name"],
                "name": f"{person['member__first_name']} {person['member__last_name']}".strip(),
                "email": person["member__email"],
            }
            for person in people
        ],
        members_count=len(access.holders(PROJECT_READ, {PROJECT: found.id})),
    )


# What a confirmed step of a plan needs to know of a project that the person reads through a role


def is_finished(user, state_id):
    """Whether the state belongs to the finished group."""
    return State.objects.filter(id=state_id, project__in=_projects(user), group=StateGroup.COMPLETED).exists()


def first_finished(user, project_id):
    """The ID of the first state of the finished group of the project, or None."""
    found = State.objects.filter(project_id=project_id, project__in=_projects(user), group=StateGroup.COMPLETED)
    return next(iter(found.order_by("sequence").values_list("id", flat=True)[:1]), None)


def has_cycle(user, project_id, id):
    """Whether the cycle is one of the project's and not archived."""
    cycles = Cycle.objects.filter(id=id, project_id=project_id, project__in=_projects(user), archived_at=None)
    return cycles.exists()


def has_modules(user, project_id, ids):
    """Whether every module is one of the project's and not archived."""
    modules = Module.objects.filter(id__in=ids, project_id=project_id, project__in=_projects(user), archived_at=None)
    return modules.count() == len(ids)


def _named(kind, rows, *columns):
    things = list(rows.values("id", "name", *columns))
    arabic = second_names.read(kind, [thing["id"] for thing in things])
    return [thing | {"name_ar": arabic.get(thing["id"], "")} for thing in things]


# Work items


def _open_items(user):
    projects = _projects(user)
    return projects, Issue.issue_objects.filter(project__in=projects)


def item(user, id):
    _, items = _open_items(user)
    found = items.filter(id=id).first()
    if not found:
        return None
    comments = IssueComment.objects.filter(issue=found).order_by("-created_at").values_list("comment_html", flat=True)
    return Item(found.name, from_html(found.description_html), [text for text in map(from_html, comments) if text])


def item_ref(user, id):
    """`(ID, code)` of a work item, such as WEB-12, or None when the person cannot open it now."""
    found = Issue.objects.filter(id=id, project__in=_projects(user)).select_related("project").first()
    return found and (found.id, f"{found.project.identifier}-{found.sequence_id}")


def place(user, what, id, period=None):
    """A `cycle`, a `module` or a `project`, and what is counted in it. The first two may have a period of their own."""
    projects, items = _open_items(user)
    if what == "project":
        found = projects.filter(id=id).first()
        items = items.filter(project=id)
    else:
        model, link = {"cycle": (Cycle, "issue_cycle"), "module": (Module, "issue_module")}[what]
        found = model.objects.filter(id=id, project__in=projects).first()
        items = items.filter(**{f"{link}__{what}": id, f"{link}__deleted_at": None})
    if not found:
        return None

    # The person's own day, as in the lists they look at.
    zone, today, closed = dates.zone(user), dates.today(user), (StateGroup.COMPLETED, StateGroup.CANCELLED)
    period = period or _own_period(what, found, zone)
    counted = {group: Q(state__group=group) for group in states.GROUPS}
    counted["late"] = Q(target_date__lt=today) & ~Q(state__group__in=closed)
    if period:
        counted |= {"finished": _within("completed_at", period, zone), "added": _within("created_at", period, zone)}
    counts = items.aggregate(total=Count("id"), **{name: Count("id", filter=which) for name, which in counted.items()})
    rows = items.order_by("-updated_at").values_list("name", "state__group", "target_date")[:MOST_TITLES]
    listed = [(name, group, bool(due and due < today and group not in closed)) for name, group, due in rows]
    return Place(found.name, period, counts, listed)


def _own_period(what, place, zone):
    if what == "cycle" and place.start_date and place.end_date:
        return tuple(timezone.localdate(moment, zone) for moment in (place.start_date, place.end_date))
    if what == "module" and place.start_date and place.target_date:
        return place.start_date, place.target_date
    return None


def _within(column, period, zone):
    first, last = period
    begin, end = (datetime.combine(day, time.min, zone) for day in (first, last + timedelta(days=1)))
    return Q(**{f"{column}__gte": begin, f"{column}__lt": end})
