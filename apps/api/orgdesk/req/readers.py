# SPDX-License-Identifier: AGPL-3.0-only

"""Who will be able to read a request, as its requester is told before sending it (FR-11.7).

Resolvers and managers are named to everyone who may send the type: they read what is written. Of a team or a
department that may also read, only the name and the size are told.
"""

from crum import get_current_user
from django.db.models import Prefetch
from django.db.models.functions import Lower

from orgdesk.core import i18n
from orgdesk.core.permissions import DEPT_REQUESTS_READ_ALL, TYPE, TYPE_REQUESTS_READ
from orgdesk.org import access, people
from orgdesk.org.access import read
from orgdesk.org.models import AudienceEntry, Department, Team
from orgdesk.org.views.members import MEMBER_COUNT
from orgdesk.req import types
from orgdesk.req.service.drafts import is_theirs

# Whoever reads a request of somebody else finds the requester in the place of `you`.
ORDER = ("you", "approvers", "resolvers", "managers", "viewers")
_groups = {}


def register(kind, fn, of_sent=None):
    """`fn(type)` returns the `item`s of this group for requests of the type. `of_sent(request)` gives them once a
    request is sent, if they do not follow the type any more."""
    if kind in _groups:
        raise ValueError(f"The readers already have {kind!r}")
    _groups[kind] = fn, of_sent


def item(label, count=None):
    """One line. `count` is how many people it stands for, if it is not a person."""
    return {"label": label, "count": count}


def for_type(type, sent=None):
    """The groups that have somebody in them. `sent` is a request that is not a draft any more."""
    found = []
    for kind in ORDER:
        if kind in _groups:
            of_type, of_sent = _groups[kind]
            found.append((kind, of_sent(sent) if sent and of_sent else of_type(type)))
    return [{"kind": kind, "items": items} for kind, items in found if items]


def of(request, user_id):
    """The same for one request, as any person who may open it is told. Once it is sent, it does not depend on the
    type any more whether the org admins read it."""
    groups = for_type(request.type, request if request.submitted_at else None)
    if not is_theirs(request, user_id):
        groups = [group for group in groups if group["kind"] != "you"]
    if request.requester and request.requester_id != user_id:
        groups.insert(0, {"kind": "requester", "items": [item(request.requester.display_name)]})
    by_switch = request.admins_can_read if request.submitted_at else request.type.admins_can_read
    return {"groups": groups, "admins_can_read": by_switch or request.shared_with_admins_at is not None}


def _you(type):
    return [item(get_current_user().display_name)]


def by_name(user_ids):
    names = people.active().filter(id__in=user_ids).order_by(Lower("display_name"), "id")
    return [item(name) for name in names.values_list("display_name", flat=True)]


def _viewers(type):
    """Who was given a role that reads the type's requests on the very type, as the grants name them, without those who
    left. The same team in two grants is one line."""
    locale = i18n.current_locale()
    given = read.given_on({TYPE: type.id}, TYPE_REQUESTS_READ)
    entries = (
        AudienceEntry.objects.filter(audience__in=given)
        .exclude(user__is_active=False)
        .select_related("user")
        .prefetch_related(
            *(
                Prefetch(name, model.objects.labelled(locale).annotate(size=MEMBER_COUNT))
                for name, model in {"team": Team, "department": Department}.items()
            )
        )
    )
    found = {(entry.kind, entry.user_id or entry.team_id or entry.department_id): entry for entry in entries}
    return sorted(map(_entry, found.values()), key=lambda entry: entry["label"].lower())


def _entry(entry):
    if place := entry.team or entry.department:
        return item(place.label, place.size)
    return item(entry.user.display_name if entry.user else i18n.t("access.everyone"))


register("you", _you)
register("resolvers", lambda type: by_name(types.resolvers(type)))
register("managers", lambda type: by_name(access.holders(DEPT_REQUESTS_READ_ALL, {TYPE: type.id})))
register("viewers", _viewers)
