# SPDX-License-Identifier: AGPL-3.0-only

"""The audit log holds IDs. This gives its reader the names behind them, as far as they may know them."""

from collections import defaultdict
from contextlib import suppress
from uuid import UUID

from orgdesk.core import i18n
from orgdesk.org.access import places, reach
from orgdesk.org.models import AudienceEntry, Role


def names_for(viewer_id, things, locale):
    """{(kind, ID as text): name} for those of the things that exist and that the viewer may know by name.

    People and roles are known to everybody here. An audience is called by those who are in it.
    """
    wanted = defaultdict(set)
    for kind, id in things:
        # An entry stays as it was written. One without a proper ID must not keep the log from opening.
        with suppress(ValueError):
            wanted[kind].add(UUID(str(id)))
    inside = defaultdict(list)
    for entry in AudienceEntry.objects.filter(audience__in=wanted.pop("audience", ())):
        thing = entry.kind, entry.user_id or entry.group_id or entry.department_id
        inside[entry.audience_id].append(thing)
        wanted[entry.kind].add(thing[1])

    found = places.names([("person", id) for id in wanted["person"]], locale)
    asked = [(kind, id) for kind in ("group", "department", "project") for id in wanted[kind]]
    if asked:
        found |= reach.known(reach.reach(viewer_id), asked, locale)
    for role in Role.objects.filter(id__in=wanted["role"]):
        found["role", role.id] = i18n.label(role.name_en, role.name_ar, locale)
    for audience_id, entries in inside.items():
        texts = [found.get(thing) or i18n.t(f"audit.thing.{thing[0]}", locale) for thing in entries]
        found["audience", audience_id] = i18n.t("audit.separator", locale).join(sorted(texts))
    return {(kind, str(id)): name for (kind, id), name in found.items()}
