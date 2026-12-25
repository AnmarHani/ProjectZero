# SPDX-License-Identifier: AGPL-3.0-only

"""What a token has given to people. They keep it when the token is over, so whoever revokes it is told."""

from collections import defaultdict

from projectzero.core import i18n
from projectzero.core.permissions import DEPARTMENT, ORGANIZATION, TYPE
from projectzero.org.access import places, read
from projectzero.org.log_names import names_for
from projectzero.org.models import DepartmentMember, Role, TeamMember
from projectzero.org.tokens.service import register_lasting


def _grants(user_id, entries):
    # Whoever gives or changes one has it in the log under its own ID, and so has whoever takes it away.
    grants = list(read.live_grants().filter(id__in={entry.target_id for entry in entries}))
    where = {grant.id: places.key(grant.place) for grant in grants}
    asked = [("role", grant.role_id) for grant in grants] + [("audience", grant.audience_id) for grant in grants]
    name = _names(user_id, asked + list(where.values()))
    return [
        (
            grant.id,
            i18n.t(
                "tokens.given_role" if where[grant.id] == places.ROOT else "tokens.given_role_there",
                people=name("audience", grant.audience_id),
                role=name("role", grant.role_id),
                place=name(*where[grant.id]),
            ),
        )
        for grant in grants
    ]


def _roles(user_id, entries):
    """Those that it changed, as far as somebody has them. A new one shows with the grant that gives it."""
    changed = {entry.target_id for entry in entries if entry.action == "role.changed"}
    held = read.live_grants().filter(role__in=changed).values("role")
    locale = i18n.current_locale()
    return [(role.id, i18n.label(role.name_en, role.name_ar, locale)) for role in Role.objects.filter(id__in=held)]


def _members(kind, model):
    def of(user_id, entries):
        added = {
            (entry.target_id, entry.after["user_id"]) for entry in entries if entry.action == f"{kind}.member_added"
        }
        there = defaultdict(list)
        for group, person in model.objects.filter(**{f"{kind}__in": {id for id, _ in added}}).values_list(kind, "user"):
            if (str(group), str(person)) in added:
                there[group].append(person)
        name = _names(user_id, [(kind, id) for id in there] + [("person", id) for ids in there.values() for id in ids])
        separator = i18n.t("audit.separator")
        return [
            (
                group,
                i18n.t(
                    "tokens.given_membership",
                    people=separator.join(sorted(name("person", id) for id in ids)),
                    place=name(kind, group),
                ),
            )
            for group, ids in there.items()
        ]

    return of


def _names(user_id, things):
    """What the person may know by name, as in the log, and the word for its kind for everything else."""
    kinds = {TYPE: "request_type"}
    locale = i18n.current_locale()
    found = names_for(user_id, [(kinds.get(kind, kind), id) for kind, id in things if kind != ORGANIZATION], locale)

    def name(kind, id):
        kind = kinds.get(kind, kind)
        return found.get((kind, str(id))) or i18n.t(f"audit.thing.{kind}", locale)

    return name


register_lasting("grant", _grants)
register_lasting("role", _roles)
register_lasting("team", _members("team", TeamMember))
register_lasting("department", _members(DEPARTMENT, DepartmentMember))
