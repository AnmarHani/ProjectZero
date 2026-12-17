# SPDX-License-Identifier: AGPL-3.0-only

"""Who an audience is: people, groups, departments or everyone, in any mix.

An entry is written as the web sends it: `{"kind": "group", "id": …}`, or `{"kind": "everyone"}`.
"""

from django.db.models import Count, Exists, OuterRef, Q

from orgdesk.org import changes, people
from orgdesk.org.models import Audience, AudienceEntry, DepartmentMember, GroupMember

Kind = AudienceEntry.Kind
_COLUMNS = {Kind.PERSON: "user_id", Kind.GROUP: "group_id", Kind.DEPARTMENT: "department_id"}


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
        {"kind": entry.kind, "id": entry.user_id or entry.group_id or entry.department_id}
        for entry in audience.entries.all()
        if entry.user_id != user_id
    ]
    return make(others) if others else None


def members(*audiences):
    """The IDs of the active people in any of them."""
    entries = AudienceEntry.objects.filter(audience__in=audiences)
    found = people.active()
    if not entries.filter(kind=Kind.EVERYONE).exists():
        found = found.filter(
            Q(id__in=entries.values("user"))
            | Q(id__in=GroupMember.objects.filter(group__in=entries.values("group")).values("user"))
            | Q(id__in=DepartmentMember.objects.filter(department__in=entries.values("department")).values("user"))
        )
    return set(found.values_list("id", flat=True))


@changes.once_per_request
def audiences_of(user_id):
    """The IDs of the audiences a person is in, directly or through a group, a department or "everyone"."""
    return set(entries_of(people.active().filter(id=user_id)).values_list("audience_id", flat=True))


def entries_of(users):
    """The entries that bring any of these people into an audience."""
    return AudienceEntry.objects.filter(
        Q(Exists(users), kind=Kind.EVERYONE)
        | Q(user__in=users)
        | Q(group__in=GroupMember.objects.filter(user__in=users).values("group"))
        | Q(department__in=DepartmentMember.objects.filter(user__in=users).values("department"))
    )


def forget(group):
    """Take a group that is being deleted out of the audiences that name it. Only `groups.delete` does this, when
    nothing uses these audiences any more."""
    AudienceEntry.objects.filter(group=group).delete()
