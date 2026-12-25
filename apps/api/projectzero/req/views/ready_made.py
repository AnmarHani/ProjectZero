# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.i18n import current_locale, t
from projectzero.core.permissions import ORG_DEPARTMENTS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.org import changes, people
from projectzero.org.models import Department
from projectzero.org.views.departments import DepartmentName
from projectzero.req import ready_made


class Wanted(serializers.Serializer):
    key = serializers.ChoiceField(list(ready_made.READY), required=False)
    name = serializers.CharField(max_length=255, required=False)
    manager = serializers.PrimaryKeyRelatedField(queryset=people.active())

    def validate(self, wanted):
        if ("key" in wanted) == ("name" in wanted):
            raise serializers.ValidationError("Needs a key or a name")
        return wanted


class NewDepartments(serializers.Serializer):
    departments = Wanted(many=True, min_length=1, max_length=20)
    with_types = serializers.BooleanField()


class ReadyDepartmentsView(PzAPIView):
    """The departments that the setup guide offers. `POST` makes several at once, all or none."""

    access_rule = ORG_DEPARTMENTS_MANAGE

    def get(self, request):
        return Response({"results": ready_made.shown()})

    def post(self, request):
        body = NewDepartments(data=request.data)
        body.is_valid(raise_exception=True)
        # Whoever makes a department for themselves gains only what is made here, so nobody asks them why.
        with changes.change(request.user, t("setup.departments_reason", current_locale())) as ch:
            made = [
                ready_made.create(ch, with_types=body.validated_data["with_types"], **wanted)
                for wanted in body.validated_data["departments"]
            ]
        rows = Department.objects.labelled(current_locale()).filter(id__in=[each.id for each in made])
        return Response({"results": DepartmentName(rows, many=True).data}, status=201)
