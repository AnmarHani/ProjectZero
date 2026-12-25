# SPDX-License-Identifier: AGPL-3.0-only

"""What every active person may open, written as rows, and what differs between two such lists.

A row is (person, kind, target, level). The kinds:

    project      a project; level is the person's level in Plane there
    request      a request they may open
    resolves     a request type whose open requests they may take; level is its department
    requests_to  a request type they may send to
    permission   level is a key and target the place where they hold it, as "department:<id>" or "organization"
    manages      a department of which they are a manager, and so an approver where a step names its managers
    field        a field limited to some roles, whose values they may see

A change of the rule opens nothing when no row was gained. A gained `resolves` row is allowed when the person read
every request of that department before (`permission` with `dept.requests.read_all`): taking them opens nothing new.
"""

from collections import defaultdict
from typing import NamedTuple
from uuid import UUID

from django.db import connection

from projectzero.core import audit, i18n
from projectzero.core.permissions import DEPARTMENT, DEPT_REQUESTS_READ_ALL, ORGANIZATION, PROJECT, TYPE
from projectzero.org import people
from projectzero.org.access import managers, places, read
from plane.db.models import User

# What a person lost when the rule changed, one entry for each person: their rows, with the names of their places.
audit.register_action("access.rule_changed", "person", keys=("lost",))
# Kind of row -> the kind of place its target is.
TARGETS = {"project": PROJECT, "resolves": TYPE, "requests_to": TYPE, "manages": DEPARTMENT}

# Gaining one of these opens something. `permission` is not among them: what a key does is in the other rows.
OPENS = ("project", "request", "resolves", "requests_to", "manages", "field")

_providers = {}


class Row(NamedTuple):
    user_id: str
    kind: str
    target_id: str
    level: str | None = None


def register(kind):
    """`@register("request")` on `fn(user_id)`, which returns (target, level) for one person."""

    def add(fn):
        if kind in _providers:
            raise ValueError(f"The comparison already has {kind!r}")
        _providers[kind] = fn
        return fn

    return add


def after():
    """The rows of every active person, as the code works them out now."""
    found = set()
    for user_id in people.active().values_list("id", flat=True):
        for kind, rows_of in _providers.items():
            found |= {Row(str(user_id), kind, str(target), _text(level)) for target, level in rows_of(user_id)}
    return found


def place_text(place):
    """A place as the snapshot writes it."""
    [(kind, id)] = place.items()
    return "organization" if id is True else f"{kind}:{id}"


def below(target):
    """The places under one, the place itself too, written as the snapshot writes them."""
    kind, _, id = target.partition(":")
    spot = (ORGANIZATION, True) if target == "organization" else (kind, UUID(id))
    return {place_text(dict([place])) for place in places.tree().under(spot)}


def told(rows):
    """One line for each row, with the names of the person and of the place, for a person to read."""
    people = User.objects.filter(id__in={row.user_id for row in rows}).values_list("id", "display_name")
    names, what = {str(id): name for id, name in people}, labels(rows)
    return "".join(f"  {names.get(str(row.user_id), row.user_id)}: {what[row]}\n" for row in rows)


def labels(rows):
    """{row: what it gives, with the name of its place}, in the language of the moment."""

    def place_of(row):
        if row.kind in TARGETS:
            return TARGETS[row.kind], UUID(row.target_id)
        if row.kind == "permission":
            kind, _, id = row.target_id.partition(":")
            return (kind, True) if kind == ORGANIZATION else (kind, UUID(id))
        return None

    things = places.names([place for row in rows if (place := place_of(row))], i18n.current_locale())

    def label(row):
        target = things.get(place_of(row)) or row.target_id
        return f"{row.kind} {target}" + (f" ({row.level})" if row.level and row.kind != "resolves" else "")

    return {row: label(row) for row in rows}


def stored():
    """The rows of the snapshot table."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT user_id, kind, target_id, level FROM pz_org_access_snapshot")
        return {Row(str(user_id), kind, target, level) for user_id, kind, target, level in cursor.fetchall()}


def store(rows):
    """Put these rows in the place of those of the snapshot table."""
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM pz_org_access_snapshot")
        cursor.executemany(
            "INSERT INTO pz_org_access_snapshot (user_id, kind, target_id, level) VALUES (%s, %s, %s, %s)", list(rows)
        )


def _text(level):
    return None if level is None else str(level)


class Differences(NamedTuple):
    gains: list
    losses: list


def differences(before, after, below=lambda place: ()):
    """Rows that `after` has and `before` lacks, and the other way round. A gain of a `resolves` row that the one
    exception allows is no gain. `below(place)` names the places under one, as the snapshot writes them: a key that was
    held at a place is not lost while it is held there or under it."""
    old, new = _keyed(before), _keyed(after)
    gains = [row for key, row in new.items() if row.kind in OPENS and _more(row, old.get(key))]
    gains = [row for row in gains if not _allowed(row, before)]
    losses = [row for key, row in old.items() if row.kind in OPENS and _more(row, new.get(key))]
    held = defaultdict(set)
    for row in after:
        if row.kind == "permission":
            held[row.user_id, row.level].add(row.target_id)
    for row in before:
        if row.kind == "permission":
            if not held[row.user_id, row.level] & {row.target_id, *below(row.target_id)}:
                losses.append(row)
    return Differences(sorted(gains), sorted(losses))


def _keyed(rows):
    """One row for each person, kind and target. A permission is one for each key as well."""
    return {
        (row.user_id, row.kind, row.target_id, row.level if row.kind == "permission" else None): row for row in rows
    }


def _more(row, other):
    """Whether `row` gives more than `other`, the row of the same person and target on the other side."""
    if other is None:
        return True
    return row.kind == "project" and int(row.level) > int(other.level)


def _allowed(row, before):
    if row.kind != "resolves":
        return False
    return Row(row.user_id, "permission", f"department:{row.level}", DEPT_REQUESTS_READ_ALL) in before


@register("project")
def _projects(user_id):
    return [(id, there.tier) for (kind, id), there in read.held(user_id).items() if kind == PROJECT and there.tier]


@register("permission")
def _permissions(user_id):
    held = read.held(user_id).items()
    return [(place_text({kind: id}), key) for (kind, id), there in held for key in there.permissions]


@register("manages")
def _manages(user_id):
    return [(id, None) for id in managers.managed_by(user_id)]
