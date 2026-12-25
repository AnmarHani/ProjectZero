# SPDX-License-Identifier: AGPL-3.0-only

"""Except for `colleague_ids`, each function takes the `ch` of an open `changes.change` block."""

from projectzero.core import audit, calendar
from projectzero.core.calendar_models import Calendar
from projectzero.core.errors import Conflict
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import DEPARTMENT
from projectzero.org import audience, grants, people, roles
from projectzero.org.access import limits
from projectzero.org.models import Department, DepartmentMember

audit.register_action("department.created", "department")
audit.register_action("department.renamed", "department")
audit.register_action("department.member_added", "department", keys=("user_id",))
audit.register_action("department.member_removed", "department", keys=("user_id",))
audit.register_action("department.working_days", "department", keys=("own", "working_days", "holidays"))


def create(ch, *, code, name_en="", name_ar=""):
    if Department.objects.filter(code=code).exists():
        raise Conflict("code_taken", {"code": code}, message_key="teams.code_taken")
    department = Department.objects.create(code=code, name_en=name_en, name_ar=name_ar)
    _record(ch, "department.created", department)
    give_default(ch, department)
    return department


def give_default(ch, department):
    """The department's default: its members read its projects and lists. An ordinary grant, which its
    managers may change or take away, known by its shape: the department, Reader on the same department."""
    members = audience.make([{"kind": audience.Kind.DEPARTMENT, "id": department.id}])
    return grants.give(ch, roles.builtin("reader"), members, {DEPARTMENT: department.id})


def is_default(grant):
    """Whether a grant has the shape of a department's default, whatever its role is now."""
    entries = list(grant.audience.entries.all())
    return (
        grant.place_type == DEPARTMENT
        and len(entries) == 1
        and entries[0].kind == audience.Kind.DEPARTMENT
        and entries[0].department_id == grant.department_id
    )


def rename(ch, department, *, name_en="", name_ar=""):
    department.name_en, department.name_ar = name_en, name_ar
    department.save(update_fields=["name_en", "name_ar", "updated_at"])
    _record(ch, "department.renamed", department)


def add_member(ch, department, user):
    if not department.members.filter(user=user).exists():
        limits.check_membership(ch.actor, department)
        join(ch, department, user)


def join(ch, department, user):
    """`add_member` without asking who makes the change: for the system, which holds nothing."""
    if not department.members.filter(user=user).exists():
        DepartmentMember.objects.create(department=department, user=user)
        ch.affected_users.add(user.id)
        _record(ch, "department.member_added", department, after={"user_id": user.id})


def remove_member(ch, department, user):
    if DepartmentMember.objects.filter(department=department, user=user).delete()[0]:
        ch.affected_users.add(user.id)
        _record(ch, "department.member_removed", department, before={"user_id": user.id})


def working_days(department):
    """`{own, week_starts, working_days, holidays}`. Without days of its own it works on the organization's."""
    own = _calendar(department)
    days = calendar.days_of(own or calendar.org_calendar())
    return {"own": own is not None, "week_starts": OrgSettings.get().week_starts, **days}


def set_working_days(ch, department, *, own, working_days, holidays):
    """Its own working days and holidays, or with `own` false the organization's again, which drops its own."""
    mine = _calendar(department)
    if not own:
        if mine:
            mine.delete()
            department.calendar_id = None
            department.save(update_fields=["calendar_id", "updated_at"])
            _record(ch, "department.working_days", department, before={"own": True}, after={"own": False})
        return
    created = mine is None
    if created:
        # It starts from the organization's hours, in its time zone.
        start = calendar.org_calendar()
        mine = Calendar.objects.create(name_en=department.code, timezone=start.timezone, week=start.week)
        department.calendar_id = mine.id
        department.save(update_fields=["calendar_id", "updated_at"])
    before, after = calendar.set_days(mine, working_days, holidays)
    if created:
        before, after = {"own": False}, {"own": True, **after}
    if changed := [key for key in after if before.get(key) != after[key]]:
        before = {key: before[key] for key in changed if key in before}
        _record(ch, "department.working_days", department, before=before, after={key: after[key] for key in changed})


def _calendar(department):
    return Calendar.objects.filter(id=department.calendar_id).first() if department.calendar_id else None


def colleague_ids(user_id):
    """The IDs of the active people in every department the person is in, the person included. A person in no
    department has none."""
    theirs = DepartmentMember.objects.filter(user=user_id).values("department")
    together = DepartmentMember.objects.filter(department__in=theirs).values("user")
    return set(people.active().filter(id__in=together).values_list("id", flat=True))


def _record(ch, action, department, **entry):
    ch.audit(action, target_id=department.id, department_id=department.id, **entry)
