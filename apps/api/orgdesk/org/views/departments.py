# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core.errors import Refused
from orgdesk.core.i18n import current_locale
from orgdesk.core.permissions import DEPARTMENT, DEPT_MEMBERS_MANAGE, ORG_DEPARTMENTS_MANAGE, ORGANIZATION
from orgdesk.core.views import OdAPIView
from orgdesk.org import access, changes, departments
from orgdesk.org.models import Department, DepartmentMember
from orgdesk.org.models.department import CODE
from orgdesk.org.views.members import MEMBER_COUNT, MembersView
from orgdesk.org.views.names import Name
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


class DepartmentsView(BasePaginator, OdAPIView):
    access_rule = "signed_in"
    write_rule = ORG_DEPARTMENTS_MANAGE

    def get(self, request):
        rows = _rows()
        if not access.can(request.user.id, ORG_DEPARTMENTS_MANAGE, {ORGANIZATION: True}):
            managed = [place[DEPARTMENT] for place in access.places_with(request.user.id, DEPT_MEMBERS_MANAGE)]
            belongs_to = DepartmentMember.objects.filter(user=request.user).values("department")
            rows = rows.filter(Q(id__in=managed) | Q(id__in=belongs_to))
        return self.paginate(request, queryset=rows, on_results=lambda rows: DepartmentRow(rows, many=True).data)

    def post(self, request):
        body = NewDepartment(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            department = departments.create(ch, **body.validated_data)
        return _answer(department, status=201)


class DepartmentView(OdAPIView):
    access_rule = ORG_DEPARTMENTS_MANAGE

    def patch(self, request, department_id):
        body = DepartmentName(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            department = get_object_or_404(Department, id=department_id)
            departments.rename(ch, department, **body.validated_data)
        return _answer(department)


class DepartmentMembersView(MembersView):
    access_rule = "custom"
    model = Department
    service = departments

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        of_this_one = access.can(request.user.id, DEPT_MEMBERS_MANAGE, {DEPARTMENT: kwargs["department_id"]})
        if not of_this_one and not access.can(request.user.id, ORG_DEPARTMENTS_MANAGE, {ORGANIZATION: True}):
            raise Refused()
