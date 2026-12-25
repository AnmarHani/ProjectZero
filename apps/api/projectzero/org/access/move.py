# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The effective changes to a branch of the tree without writing it."""

from collections import defaultdict

from django.db.models import Q

from projectzero.core import i18n
from projectzero.core.permissions import DEPARTMENT, FOLDER, PROJECT, TYPE
from projectzero.org import audience, grants, people
from projectzero.org.access import places, read

GROUPS = ("gain", "lose", "keep")


def _members(entry, active, accounts):
    """A service account counts where it is named, so that whoever moves something reads that a program gains it."""
    if entry.kind == audience.Kind.EVERYONE:
        return active, i18n.t("access.everyone")
    if entry.user_id:
        return accounts & {entry.user_id}, entry.user.display_name
    group = entry.team or entry.department
    return active.intersection(member.user_id for member in group.members.all()), group.label


def _branch(tree, thing, parent):
    """Limit inheritance to the chain and branch we are comparing, keeping every child grant."""
    chain = [thing, *tree.chain(parent)]
    inside = {above: [child] for child, above in zip(chain, chain[1:])}
    inside[thing] = tree.inside.get(thing, ())
    return places.Tree(tree.parent | {thing: parent}, inside)


def _keys(grant, branch, spots):
    held = read.from_grants([grant], branch)
    return {(spot, key) for spot in spots if spot in held for key in held[spot].permissions}


def compare(thing, destination, visible, actor_id, knows_groups):
    """Load the two chains and their audiences once. Count a person once per change, even with overlapping grants."""
    tree = places.tree()
    before = _branch(tree, thing, tree.parent[thing])
    after = _branch(tree, thing, destination)
    spots = set(tree.under(thing))
    needed = spots.union(before.chain(thing), after.chain(thing))
    on = Q(place_type=places.ROOT[0])
    for kind in (DEPARTMENT, FOLDER, PROJECT, TYPE):
        on |= Q(**{kind + "_id__in": [id for k, id in needed if kind == k]})
    rows = grants.with_names(read.live_grants().filter(on)).prefetch_related(
        "audience__entries__team__members", "audience__entries__department__members"
    )
    kinds = dict(people.with_service_accounts().values_list("id", "is_bot"))
    accounts, active = set(kinds), {id for id, is_bot in kinds.items() if not is_bot}
    old, new = defaultdict(set), defaultdict(set)
    lines, signature = [], []
    for grant in rows:
        was, now = _keys(grant, before, spots), _keys(grant, after, spots)
        if not was and not now:
            continue
        source = places.key(grant.place)
        for entry in sorted(grant.audience.entries.all(), key=lambda entry: entry.id):
            members, label = _members(entry, active, accounts)
            signature.append((grant.id, entry.id, sorted(members), sorted(was), sorted(now)))
            for member in members:
                old[member].update(was)
                new[member].update(now)
            # A hidden child or a group outside the mover's directory contributes only to totals.
            if source not in visible:
                continue
            if entry.team_id or entry.department_id:
                if not knows_groups and actor_id not in members and (DEPARTMENT, entry.department_id) not in visible:
                    continue
            line = {
                "who": {
                    "kind": entry.kind,
                    "id": entry.user_id or entry.team_id or entry.department_id,
                    "label": label,
                },
                "role": {"key": grant.role.key, "name": grant.role.label},
                "source": {"kind": source[0], "place": visible[source]},
            }
            lines.append((line, members, was, now, grant))

    gain = {member: new[member] - old[member] for member in new if new[member] - old[member]}
    lose = {member: old[member] - new[member] for member in old if old[member] - new[member]}
    keep = new.keys() - gain.keys() - lose.keys()
    result = {
        "gain_people": len(gain),
        "lose_people": len(lose),
        "keep_people": len(keep),
        **{key: [] for key in GROUPS},
    }
    audit = {key: [] for key in GROUPS}
    for line, members, was, now, grant in lines:
        counts = {
            "gain": sum(bool(now & gain[member]) for member in members & gain.keys()),
            "lose": sum(bool(was & lose[member]) for member in members & lose.keys()),
            "keep": len(members & keep) if now else 0,
        }
        for key, count in counts.items():
            if count:
                result[key].append(line | {"who": line["who"] | {"people": count}})
                who = {k: v for k, v in line["who"].items() if k != "label"}
                audit[key].append({"who": who | {"people": count}, "role": grant.role_id, "source": grant.place})
    return result, set(new), signature, audit
