# SPDX-License-Identifier: AGPL-3.0-only

"""Each function takes the `ch` of an open `changes.change` block."""

from orgdesk.core import audit
from orgdesk.core.errors import Conflict
from orgdesk.org.access import limits
from orgdesk.org.models import Department, DepartmentMember

audit.register_action("department.created", "department")
audit.register_action("department.renamed", "department")
audit.register_action("department.member_added", "department", keys=("user_id",))
audit.register_action("department.member_removed", "department", keys=("user_id",))


def create(ch, *, code, name_en="", name_ar=""):
    if Department.objects.filter(code=code).exists():
        raise Conflict("code_taken", {"code": code}, message_key="groups.code_taken")
    department = Department.objects.create(code=code, name_en=name_en, name_ar=name_ar)
    _record(ch, "department.created", department)
    return department


def rename(ch, department, *, name_en="", name_ar=""):
    department.name_en, department.name_ar = name_en, name_ar
    department.save(update_fields=["name_en", "name_ar", "updated_at"])
    _record(ch, "department.renamed", department)


def add_member(ch, department, user):
    if not department.members.filter(user=user).exists():
        limits.check_membership(ch.actor, department)
        DepartmentMember.objects.create(department=department, user=user)
        ch.affected_users.add(user.id)
        _record(ch, "department.member_added", department, after={"user_id": user.id})


def remove_member(ch, department, user):
    if DepartmentMember.objects.filter(department=department, user=user).delete()[0]:
        ch.affected_users.add(user.id)
        _record(ch, "department.member_removed", department, before={"user_id": user.id})


def _record(ch, action, department, **entry):
    ch.audit(action, target_id=department.id, department_id=department.id, **entry)
