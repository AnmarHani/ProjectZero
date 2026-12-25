# SPDX-License-Identifier: AGPL-3.0-only

"""Where a team is used. What is used somewhere is not deleted."""

from collections import Counter

from projectzero.core import i18n
from projectzero.org.access import places, reach, read

_sources = []


def register_source(fn):
    """`fn(team)` returns a line for each use of the team: its `kind`, its `place` and what else the screen shows.

    Whatever names an audience or a team needs one. Otherwise `teams.delete` takes the team out of it unasked.
    """
    _sources.append(fn)
    return fn


def uses_of(team):
    return [use for fn in _sources for use in fn(team)]


def shown_to(user_id, uses):
    """By name where the person may know the place. Of the others only how many there are in each kind of place."""
    names = reach.known(reach.reach(user_id), [places.key(use["place"]) for use in uses])
    shown, hidden = [], Counter()
    for use in uses:
        place = places.key(use["place"])
        if place in names:
            shown.append(use | {"label": names[place]})
        else:
            hidden[place[0]] += 1
    return {"uses": shown, "hidden": hidden}


@register_source
def grants_of(team):
    locale = i18n.current_locale()
    grants = read.live_grants().filter(audience__entries__team=team).select_related("role").order_by("created_at")
    return [
        {"kind": "grant", "place": grant.place, "role": i18n.label(grant.role.name_en, grant.role.name_ar, locale)}
        for grant in grants
    ]
