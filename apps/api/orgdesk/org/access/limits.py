# SPDX-License-Identifier: AGPL-3.0-only

"""Nobody gives what they do not hold themselves, whether by a grant, a membership or a change to a role (FR-04.14).

Who holds `org.access.manage` is the exception: they may give anything, and `reach` asks them for a reason when they
give it to themselves.
"""

from orgdesk.core.errors import Refused
from orgdesk.core.permissions import (
    DEPARTMENT,
    DEPT_ACCESS_GRANT,
    ORG_ACCESS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_ACCESS_GRANT,
)
from orgdesk.org.access import places, read

# What lets a person decide about roles in one place. `org.access.manage` does so everywhere.
DECIDES = {DEPARTMENT: DEPT_ACCESS_GRANT, PROJECT: PROJECT_ACCESS_GRANT}


def may_decide(user_id, place):
    [place_type] = place
    return _decides_everywhere(user_id) or read.can(user_id, DECIDES.get(place_type), place)


def check_grant(actor, role, place):
    if not may_decide(actor.id, place):
        raise Refused()
    there = places.key(places.parse(place))
    if missing := _missing(actor, {there: read.conferred(role, there[0])}):
        raise Refused(
            "cannot_grant_more_than_you_hold",
            {"permissions": sorted(missing)},
            message_key="access.cannot_grant_more_than_you_hold",
        )


def check_membership(actor, group_or_department):
    kind, id = group_or_department._meta.model_name, group_or_department.id
    if _missing(actor, {place: there.permissions for place, there in conferred_by(kind, id).items()}):
        # Which permissions and where is not for everybody to know who may change the members.
        raise Refused("confers_more_than_you_hold", {kind: str(id)}, message_key="access.confers_more_than_you_hold")


def check_role(actor, role, added):
    """A permission that is written into a role reaches everyone who has the role, in each place where they have it.
    A role in the organization has only one place, so it is refused before anybody has it."""
    if role.place_type == ORGANIZATION:
        where = [(ORGANIZATION, True)]
    else:
        where = read.by_place(read.live_grants().filter(role=role))
    if missing := _missing(actor, dict.fromkeys(where, set(added))):
        raise Refused(
            "cannot_grant_more_than_you_hold",
            {"permissions": sorted(missing)},
            message_key="access.role_holds_more_than_you",
        )


def conferred_by(kind, id):
    """What the grants of a "group" or "department" give to each member, in the form of `access.held`."""
    return read.by_place(read.live_grants().filter(**{f"audience__entries__{kind}": id}))


def _missing(actor, given):
    """What the actor does not hold of `given`, the permissions by place."""
    if _decides_everywhere(actor.id):
        return set()
    own = read.held(actor.id)
    return {key for place, keys in given.items() for key in keys - own.get(place, read.Held()).permissions}


def _decides_everywhere(user_id):
    return read.can(user_id, ORG_ACCESS_MANAGE, {ORGANIZATION: True})
