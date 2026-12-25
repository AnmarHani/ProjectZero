# SPDX-License-Identifier: AGPL-3.0-only

"""When people are away and whom they chose to decide for them.

Everybody may know that somebody is away today and until when. The dates of a later leave and the stand-in are for the
person, for whoever manages people and for the stand-in. Whoever answers for the person sees in the workload that they
have no hours on those days, and not why.
"""

from datetime import timedelta

from django.utils import timezone

from projectzero.core import audit, zones
from projectzero.core.errors import Conflict, Invalid
from projectzero.org import people
from projectzero.org.models import Leave, Person

DAY = timedelta(days=1)

KEYS = ("starts_on", "ends_on", "stand_in_id")
audit.register_action("person.leave_set", "person", keys=KEYS)
audit.register_action("person.leave_ended", "person", keys=KEYS)


def current(user):
    """The leave that they are on, or else the next one, or None. There is never more than one that is not over."""
    rows = Leave.objects.filter(user=user, ends_on__gte=zones.today(user)).select_related("stand_in")
    return rows.order_by("starts_on").first()


def on_leave():
    """`{user ID: their leave}` of everybody who is away today, by the day it is where each of them is."""
    day = timezone.now().date()
    near = Leave.objects.filter(starts_on__lte=day + DAY, ends_on__gte=day - DAY, user__in=people.active())
    return {
        row.user_id: row
        for row in near.select_related("user").order_by("starts_on")
        if row.starts_on <= zones.today(row.user) <= row.ends_on
    }


def days_of(user_ids, first, last):
    """`{user ID: the dates on which they are away}` from the day `first` to the day `last`, both included. Days on
    which nobody works are in it too: the working calendar knows those."""
    found = {id: set() for id in user_ids}
    rows = Leave.objects.filter(user__in=found, starts_on__lte=last, ends_on__gte=first)
    for user_id, start, end in rows.values_list("user_id", "starts_on", "ends_on"):
        start, end = max(start, first), min(end, last)
        found[user_id] |= {start + DAY * n for n in range((end - start).days + 1)}
    return found


def save(ch, user, starts_on, ends_on, stand_in=None):
    """In the place of the leave that they are on or that comes next."""
    today = zones.today(user)
    if ends_on < starts_on:
        raise Invalid("ends_before_it_starts", message_key="leave.ends_before_it_starts")
    if ends_on < today:
        raise Invalid("leave_is_over", message_key="leave.leave_is_over")
    if stand_in == user:
        raise Conflict("own_stand_in", message_key="leave.own_stand_in")

    row = current(user)
    if row and row.starts_on < today <= starts_on:
        # They come back before they leave again. The days that they were away stay.
        _close(row, today)
        row = None
    before = _state(row)
    row = row or Leave(user=user)
    row.starts_on, row.ends_on, row.stand_in, row.set_by = starts_on, ends_on, stand_in, ch.actor
    if before == _state(row):
        return
    row.save()
    ch.affected_users.add(user.id)
    ch.audit("person.leave_set", target_id=user.id, before=before, after=_state(row))


def end(ch, user):
    """They are back, or do not leave after all."""
    row = current(user)
    if row is None:
        return
    ch.audit("person.leave_ended", target_id=user.id, before=_state(row))
    _close(row, zones.today(user))
    ch.affected_users.add(user.id)


def decides_for(user_id, away):
    """The IDs of those who may decide for somebody on leave, the first choice first. `away` is from `on_leave`."""
    chosen = away[user_id].stand_in_id
    manager = Person.objects.filter(user=user_id).values_list("manager_id", flat=True).first()
    here = set(people.active().filter(id__in=[id for id in (chosen, manager) if id]).values_list("id", flat=True))
    return [id for id in (chosen, manager) if id in here and id not in away]


def stands_in_for(user_id):
    """The IDs of those who chose this person, today or for a leave that comes."""
    day = timezone.now().date() - DAY
    return set(Leave.objects.filter(stand_in=user_id, ends_on__gte=day).values_list("user_id", flat=True))


def _close(row, today):
    if row.starts_on < today:
        row.ends_on = today - DAY
        row.save(update_fields=["ends_on", "updated_at"])
    else:
        row.delete()


def _state(row):
    if row is None:
        return None
    return {"starts_on": str(row.starts_on), "ends_on": str(row.ends_on), "stand_in_id": row.stand_in_id}
