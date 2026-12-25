# SPDX-License-Identifier: AGPL-3.0-only

"""How many hours a week a person works, where it is not the organization's working week."""

from collections import defaultdict

from projectzero.core import audit
from projectzero.core.permissions import DEPARTMENT, DEPT_MEMBERS_MANAGE, ORG_PEOPLE_MANAGE, ORGANIZATION
from projectzero.org import access, people
from projectzero.org.models import Capacity, DepartmentMember

audit.register_action("person.hours_changed", "person", keys=("hours_per_week", "starts_on"))


def may_set(viewer_id):
    """The people whose hours the viewer may set: everybody for who manages people, otherwise those of the departments
    whose members they manage."""
    if access.can(viewer_id, ORG_PEOPLE_MANAGE, {ORGANIZATION: True}):
        return people.active()
    departments = [place[DEPARTMENT] for place in access.places_with(viewer_id, DEPT_MEMBERS_MANAGE)]
    return people.active().filter(id__in=DepartmentMember.objects.filter(department__in=departments).values("user"))


def of(person_ids):
    """`{person id: [(first day, hours or None)]}`, the oldest first, only for who has a row."""
    found = defaultdict(list)
    rows = Capacity.objects.filter(person__in=person_ids).order_by("starts_on")
    for person_id, starts_on, hours in rows.values_list("person_id", "starts_on", "hours_per_week"):
        found[person_id].append((starts_on, hours))
    return found


def on(rows, day):
    """The hours a week on a day, None for the organization's."""
    hours = None
    for starts_on, each in rows:
        if starts_on > day:
            break
        hours = each
    return hours


def put(ch, person_id, hours, starts_on):
    """The hours from a day on. What was planned for later days goes with it."""
    rows = of([person_id])[person_id]
    before = on(rows, starts_on)
    Capacity.objects.filter(person=person_id, starts_on__gte=starts_on).delete()
    if on([row for row in rows if row[0] < starts_on], starts_on) != hours:
        Capacity.objects.create(person_id=person_id, hours_per_week=hours, starts_on=starts_on)
    if before != hours or any(day > starts_on for day, _ in rows):
        ch.audit(
            "person.hours_changed",
            target_id=person_id,
            before={"hours_per_week": _text(before)},
            after={"hours_per_week": _text(hours), "starts_on": starts_on.isoformat()},
        )


def _text(hours):
    return None if hours is None else f"{hours:g}"
