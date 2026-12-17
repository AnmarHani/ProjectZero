# SPDX-License-Identifier: AGPL-3.0-only

"""Who an audience is: people, groups, departments or everyone, in any mix.

An entry is written as the web sends it: `{"kind": "group", "id": …}`, or `{"kind": "everyone"}`.
"""

from crum import get_current_request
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


def members(audience):
    """The IDs of the active people in it."""
    entries = audience.entries.all()
    found = people.active()
    if not entries.filter(kind=Kind.EVERYONE).exists():
        found = found.filter(
            Q(id__in=entries.values("user"))
            | Q(id__in=GroupMember.objects.filter(group__in=entries.values("group")).values("user"))
            | Q(id__in=DepartmentMember.objects.filter(department__in=entries.values("department")).values("user"))
        )
    return set(found.values_list("id", flat=True))


def audiences_of(user_id):
    """The IDs of the audiences a person is in, directly or through a group, a department or "everyone".

    Read once per request. A change in the same request counts at once.
    """
    request = get_current_request()
    if request is None or changes.is_open():
        return _audiences_of(user_id)
    known = request.__dict__.setdefault("od_audiences", {})
    if user_id not in known:
        known[user_id] = _audiences_of(user_id)
    return known[user_id]


@changes.before_commit
def _forget(ch):
    if request := get_current_request():
        request.__dict__.pop("od_audiences", None)


def _audiences_of(user_id):
    if not people.active().filter(id=user_id).exists():
        return set()
    entries = AudienceEntry.objects.filter(
        Q(kind=Kind.EVERYONE)
        | Q(user=user_id)
        | Q(group__in=GroupMember.objects.filter(user=user_id).values("group"))
        | Q(department__in=DepartmentMember.objects.filter(user=user_id).values("department"))
    )
    return set(entries.values_list("audience_id", flat=True))
