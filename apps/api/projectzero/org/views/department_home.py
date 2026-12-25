# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.views import PzAPIView
from projectzero.core.views_branding import LinkSerializer
from projectzero.org import changes, department_home
from projectzero.org.models.department_home import ABOUT_LENGTH, MOST_LINKS, MOST_PINS


class About(serializers.Serializer):
    en = serializers.CharField(max_length=ABOUT_LENGTH, allow_blank=True, default="")
    ar = serializers.CharField(max_length=ABOUT_LENGTH, allow_blank=True, default="")


class NewHome(serializers.Serializer):
    about = About()
    links = LinkSerializer(many=True, max_length=MOST_LINKS)
    pins = serializers.ListField(child=serializers.UUIDField(), max_length=MOST_PINS)


class DepartmentHomeView(PzAPIView):
    """Anyone who finds the department in their tree reads it; `department_home.replace` checks who may change it."""

    access_rule = "custom"

    def get(self, request, department_id):
        return Response(department_home.read(request.user.id, department_id))

    def put(self, request, department_id):
        body = NewHome(data=request.data)
        body.is_valid(raise_exception=True)
        with changes.change(request.user) as ch:
            department_home.replace(ch, department_id, **body.validated_data)
        return Response(department_home.read(request.user.id, department_id))
