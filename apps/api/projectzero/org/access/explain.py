# SPDX-License-Identifier: AGPL-3.0-only

from collections import defaultdict
from functools import reduce
from operator import or_

from django.db.models import Q

from projectzero.core.permissions import ORGANIZATION, PROJECT_READ
from projectzero.org import audience, grants, people
from projectzero.org.access import places, read
from projectzero.org.models import Grant


def explain(user_id, *, place=None, item_id=None):
    """Why a person has access: a line for every entry of an audience through which a grant reaches them.

    With a department, a folder, a project or a type, what they have there, from grants on it and on the places
    above it; each line has the place of its grant. With the organization or with nothing, what they have anywhere.
    With an item, why they can read it.
    """
    found = read.live_grants()
    lent = []
    if item_id:
        place = places.of_issue(item_id)
        if not place:
            return []
        found = found.filter(role__permissions__contains=[PROJECT_READ])
        lent = read.emergency_access(user_id).filter(issue=item_id).select_related("granted_by").order_by("created_at")
    if place and ORGANIZATION not in place:
        found = found.filter(on_chain(place))
    found = found.filter(audience__in=audience.audiences_of(user_id))
    through = set(audience.entries_of(people.active().filter(id=user_id)).values_list("id", flat=True))

    return [
        {
            "kind": "grant",
            "grant": grant.id,
            "place": grant.place,
            "role": grant.role,
            "via": entry,
            "by": grant.created_by,
            "since": grant.created_at,
            "until": None,
        }
        for grant in grants.with_names(found)
        for entry in grant.audience.entries.all()
        if entry.id in through
    ] + [
        {
            "kind": "emergency_access",
            "grant": None,
            "place": place,
            "role": None,
            "via": None,
            "by": row.granted_by,
            "since": row.created_at,
            "until": row.expires_at,
        }
        for row in lent
    ]


def ways_in(place=None):
    """{user ID: [(grant, entry of its audience), …]}: how each person comes to their roles, in one place with what
    reaches it from above or in all of them, the oldest grant first. It takes the same few queries for any number of
    people."""
    found = defaultdict(list)
    rows = grants.with_names(read.live_grants().filter(on_chain(place) if place else Q()))
    for grant in rows.prefetch_related("audience__entries__team__members", "audience__entries__department__members"):
        for entry in grant.audience.entries.all():
            if entry.kind == audience.Kind.EVERYONE:
                user_ids = people.active().values_list("id", flat=True)
            elif entry.user_id:
                user_ids = [entry.user_id]
            else:
                user_ids = [member.user_id for member in (entry.team or entry.department).members.all()]
            for user_id in user_ids:
                found[user_id].append((grant, entry))
    return found


def on_chain(place):
    """For `Grant.objects.filter`: the grants on the place and on every place above it. None for what is no place."""
    spots = places.chain(place)
    return reduce(or_, (Q(**Grant.columns(spot)) for spot in spots)) if spots else Q(pk__in=[])
