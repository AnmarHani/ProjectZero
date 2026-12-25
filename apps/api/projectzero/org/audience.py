# SPDX-License-Identifier: AGPL-3.0-only

"""Who an audience is: people, teams, departments or everyone, in any mix.

An entry is written as the web sends it: `{"kind": "team", "id": …}`, or `{"kind": "everyone"}`.
"""

from django.db.models import Count, Exists, OuterRef, Q

from projectzero.org import changes, people
from projectzero.org.models import Audience, AudienceEntry, DepartmentMember, TeamMember

Kind = AudienceEntry.Kind
_COLUMNS = {Kind.PERSON: "user_id", Kind.TEAM: "team_id", Kind.DEPARTMENT: "department_id"}


def make(entries):
    """The audience with exactly these entries. Several places may get the same one."""
    everyone = Kind.EVERYONE
    wanted = {(entry["kind"], "" if entry["kind"] == everyone else str(entry["id"])) for entry in entries}
    rows = [{"kind": kind} if kind == everyone else {"kind": kind, _COLUMNS[kind]: id} for kind, id in wanted]
    same = Audience.objects.annotate(size=Count("entries")).filter(size=len(rows))
    for row in rows:
        same = same.filter(Exists(AudienceEntry.objects.filter(audience=OuterRef("pk"), **row)))
    if found := same.first():
        return found
    audience = Audience.objects.create()
    AudienceEntry.objects.bulk_create([AudienceEntry(audience=audience, **row) for row in rows])
    return audience


def without(audience, user_id):
    """The audience of all the others it names, or None if there are no others."""
    others = [
        {"kind": entry.kind, "id": entry.user_id or entry.team_id or entry.department_id}
        for entry in audience.entries.all()
        if entry.user_id != user_id
    ]
    return make(others) if others else None


def members(*audiences):
    """The IDs of the active people in any of them. No service account, see `reached`."""
    entries = AudienceEntry.objects.filter(audience__in=audiences)
    found = people.active()
    if not entries.filter(kind=Kind.EVERYONE).exists():
        found = found.filter(
            Q(id__in=entries.values("user"))
            | Q(id__in=TeamMember.objects.filter(team__in=entries.values("team")).values("user"))
            | Q(id__in=DepartmentMember.objects.filter(department__in=entries.values("department")).values("user"))
        )
    return set(found.values_list("id", flat=True))


def reached(*audiences):
    """Those people and the service accounts that are named: everyone whose access follows from the audiences."""
    named = AudienceEntry.objects.filter(audience__in=audiences, user__pz_service_account__isnull=False)
    return members(*audiences) | set(named.values_list("user_id", flat=True))


@changes.once_per_request
def audiences_of(user_id):
    """The IDs of the audiences a person is in, directly or through a team, a department or "everyone". A service
    account is in those that name it and in no other."""
    return set(entries_of(people.with_service_accounts().filter(id=user_id)).values_list("audience_id", flat=True))


def entries_of(users):
    """The entries that bring any of these accounts into an audience."""
    persons = users.filter(is_bot=False)
    return AudienceEntry.objects.filter(
        Q(Exists(persons), kind=Kind.EVERYONE)
        | Q(user__in=users)
        | Q(team__in=TeamMember.objects.filter(user__in=persons).values("team"))
        | Q(department__in=DepartmentMember.objects.filter(user__in=persons).values("department"))
    )


def forget(team):
    """Take a team that is being deleted out of the audiences that name it. Only `teams.delete` does this, when
    nothing uses these audiences any more."""
    AudienceEntry.objects.filter(team=team).delete()
