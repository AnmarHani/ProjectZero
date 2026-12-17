# SPDX-License-Identifier: AGPL-3.0-only

"""Who will be able to read a request, as its requester is told before sending it (FR-11.7).

Resolvers and managers are named to everyone who may send the type: they read what is written. Of a group or a
department that may also read, only the name and the size are told.
"""

from crum import get_current_user
from django.db.models import Prefetch
from django.db.models.functions import Lower

from orgdesk.core import i18n
from orgdesk.org import people
from orgdesk.org.access import managers
from orgdesk.org.models import AudienceEntry, Department, Group
from orgdesk.org.views.members import MEMBER_COUNT
from orgdesk.req import types

ORDER = ("you", "approvers", "resolvers", "managers", "viewers")
_groups = {}


def register(kind, fn):
    """`fn(type)` returns the `item`s of this group for requests of the type."""
    if kind in _groups:
        raise ValueError(f"The readers already have {kind!r}")
    _groups[kind] = fn


def item(label, count=None):
    """One line. `count` is how many people it stands for, if it is not a person."""
    return {"label": label, "count": count}


def for_type(type):
    """The groups that have somebody in them."""
    found = ((kind, _groups[kind](type)) for kind in ORDER if kind in _groups)
    return [{"kind": kind, "items": items} for kind, items in found if items]


def _you(type):
    return [item(get_current_user().display_name)]


def _people(user_ids):
    names = people.active().filter(id__in=user_ids).order_by(Lower("display_name"), "id")
    return [item(name) for name in names.values_list("display_name", flat=True)]


def _viewers(type):
    """As the list was written, without those who left."""
    locale = i18n.current_locale()
    entries = (
        AudienceEntry.objects.filter(audience=type.viewer_audience_id)
        .exclude(user__is_active=False)
        .select_related("user")
        .prefetch_related(
            *(
                Prefetch(name, model.objects.labelled(locale).annotate(size=MEMBER_COUNT))
                for name, model in {"group": Group, "department": Department}.items()
            )
        )
    )
    return sorted(map(_entry, entries), key=lambda entry: entry["label"].lower())


def _entry(entry):
    if place := entry.group or entry.department:
        return item(place.label, place.size)
    return item(entry.user.display_name if entry.user else i18n.t("access.everyone"))


register("you", _you)
register("resolvers", lambda type: _people(types.resolvers(type)))
register("managers", lambda type: _people(managers.department_managers(type.department_id)))
register("viewers", _viewers)
