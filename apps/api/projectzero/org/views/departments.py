# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.calendar_views import Holiday
from projectzero.core.errors import Refused
from projectzero.core.i18n import current_locale
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_ACCESS_GRANT,
    DEPT_MEMBERS_MANAGE,
    DEPT_SETTINGS_MANAGE,
    DEPT_STRUCTURE_MANAGE,
    ORG_ACCESS_MANAGE,
    ORG_DEPARTMENTS_MANAGE,
    ORGANIZATION,
)
from projectzero.core.views import PzAPIView
from projectzero.org import access, changes, departments
from projectzero.org.models import Department, DepartmentMember, Folder
from projectzero.org.models.department import CODE
from projectzero.org.views.folders import FolderRow
from projectzero.org.views.members import MEMBER_COUNT, MembersView
from projectzero.org.views.names import Name
from plane.utils.paginator import BasePaginator


class DepartmentName(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    name = Name()
    code = serializers.CharField(read_only=True)


class DepartmentRow(DepartmentName):
    member_count = serializers.IntegerField(read_only=True)


class NewDepartment(DepartmentRow):
    code = serializers.RegexField(CODE)


def _rows():
    return Department.objects.labelled(current_locale()).annotate(member_count=MEMBER_COUNT)


def _answer(department, status=200):
    return Response(DepartmentRow(_rows().get(id=department.id)).data, status=status)


class DepartmentsView(BasePaginator, PzAPIView):
    access_rule = "signed_in"
    write_rule = ORG_DEPARTMENTS_MANAGE

    def get(self, request):
        rows = _rows()
        if not access.can(request.user.id, ORG_DEPARTMENTS_MANAGE, {ORGANIZATION: True}):
            managed = [
                place[DEPARTMENT]
                for permission in (DEPT_MEMBERS_MANAGE, DEPT_SETTINGS_MANAGE, DEPT_STRUCTURE_MANAGE)
                for place in access.places_with(request.user.id, permission)
                if DEPARTMENT in place
            ]
            belongs_to = DepartmentMember.objects.filter(user=request.user).values("department")
            rows = rows.filter(Q(id__in=managed) | Q(id__in=belongs_to))
        return self.paginate(request, queryset=rows, on_results=lambda rows: DepartmentRow(rows, many=True).data)

    def post(self, request):
        body = NewDepartment(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            department = departments.create(ch, **body.validated_data)
        return _answer(department, status=201)


def _may(user_id, department_id):
    """What the person may do on the department's settings page, in the words of `can`. None: no page for them."""
    org, here = {ORGANIZATION: True}, {DEPARTMENT: department_id}
    runs_all = access.can(user_id, ORG_DEPARTMENTS_MANAGE, org)
    words = {
        "rename": runs_all,
        "members": runs_all or access.can(user_id, DEPT_MEMBERS_MANAGE, here),
        "roles": access.can(user_id, ORG_ACCESS_MANAGE, org) or access.can(user_id, DEPT_ACCESS_GRANT, here),
        "folders": access.can(user_id, DEPT_SETTINGS_MANAGE, here),
    }
    # Giving roles alone opens the window "People and roles", not this page.
    if not (runs_all or words["members"] or words["folders"] or access.can(user_id, DEPT_STRUCTURE_MANAGE, here)):
        return None
    return [word for word, may in words.items() if may]


class DepartmentView(PzAPIView):
    # Who runs every department, or this one. Any other caller is refused, also for one that does not exist.
    access_rule = "custom"

    def get(self, request, department_id):
        """The department's settings page: its names and code, its folders, and what the caller may change there."""
        can = _may(request.user.id, department_id)
        if can is None:
            raise Refused()
        department = get_object_or_404(_rows(), id=department_id)
        # As in the tree: only who runs the department finds its folders here, and not how full they are, because
        # they may hold what this person may not open.
        folders = Folder.objects.labelled(current_locale()).filter(department=department) if "folders" in can else []
        return Response(
            {
                **DepartmentRow(department).data,
                "can": can,
                "folders": FolderRow(sorted(folders, key=lambda one: (one.sort_order, one.created_at)), many=True).data,
            }
        )

    def patch(self, request, department_id):
        if not access.can(request.user.id, ORG_DEPARTMENTS_MANAGE, {ORGANIZATION: True}):
            raise Refused()
        body = DepartmentName(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            department = get_object_or_404(Department, id=department_id)
            departments.rename(ch, department, **body.validated_data)
        return _answer(department)


class DepartmentWorkingDays(serializers.Serializer):
    own = serializers.BooleanField()
    working_days = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6), max_length=7, required=False, default=list
    )
    holidays = serializers.ListField(child=Holiday(), required=False, default=list)


class DepartmentWorkingDaysView(PzAPIView):
    """The days that the time targets of its requests and their closing count."""

    access_rule = DEPT_SETTINGS_MANAGE

    def get(self, request, department_id):
        return Response(departments.working_days(get_object_or_404(Department, id=department_id)))

    def put(self, request, department_id):
        body = DepartmentWorkingDays(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            department = get_object_or_404(Department, id=department_id)
            departments.set_working_days(ch, department, **body.validated_data)
        return Response(departments.working_days(department))


class DepartmentMembersView(MembersView):
    access_rule = "custom"
    model = Department
    service = departments

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        of_this_one = access.can(request.user.id, DEPT_MEMBERS_MANAGE, {DEPARTMENT: kwargs["department_id"]})
        if not of_this_one and not access.can(request.user.id, ORG_DEPARTMENTS_MANAGE, {ORGANIZATION: True}):
            raise Refused()
