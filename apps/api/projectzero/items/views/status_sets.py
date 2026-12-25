# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.permissions import PROJECT, PROJECT_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.items import status_sets as sets
from projectzero.items.status_models import GROUPS
from projectzero.org import access
from projectzero.org.access import places


class Names(serializers.Serializer):
    en = serializers.CharField(max_length=255, required=False, allow_blank=True)
    ar = serializers.CharField(max_length=255, required=False, allow_blank=True)


class Details(serializers.Serializer):
    name = Names()
    is_standard = serializers.BooleanField(required=False)


class New(Details):
    place = serializers.JSONField()
    copy_of = serializers.UUIDField(required=False)


class Status(serializers.Serializer):
    name = Names()
    color = serializers.RegexField(r"^#(?:[a-fA-F0-9]{3}|[a-fA-F0-9]{6})$")
    group = serializers.ChoiceField(choices=GROUPS)
    default = serializers.BooleanField(required=False)


class Delete(serializers.Serializer):
    move_to = serializers.UUIDField(required=False)


class Order(serializers.Serializer):
    statuses = serializers.ListField(child=serializers.UUIDField())


class Selection(serializers.Serializer):
    set = serializers.UUIDField()


class Confirm(Selection):
    token = serializers.CharField(max_length=128)
    map = serializers.DictField(child=serializers.UUIDField())


def valid(serializer):
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class Collections(PzAPIView):
    access_rule = "custom"

    def get(self, request):
        return Response(sets.offered(request.user.pk, places.parse(request.query_params.get("place"))))

    @transaction.atomic
    def post(self, request):
        data = valid(New(data=request.data))
        data["place"] = places.parse(data["place"])
        made = sets.create(request.user.pk, **data)
        return Response(sets.report(request.user.pk, made), status=201)


class Collection(PzAPIView):
    access_rule = "custom"

    @transaction.atomic
    def patch(self, request, set_id):
        row = sets.lock(set_id, request.user.pk)
        sets.edit(row, **valid(Details(data=request.data, partial=True)))
        return Response(sets.report(request.user.pk, row))

    @transaction.atomic
    def delete(self, request, set_id):
        sets.remove(request.user.pk, sets.lock(set_id, request.user.pk))
        return Response(status=204)


class Statuses(PzAPIView):
    access_rule = "custom"

    @transaction.atomic
    def post(self, request, set_id):
        row = sets.lock(set_id, request.user.pk)
        sets.change(request.user, row, valid(Status(data=request.data)))
        return Response(sets.report(request.user.pk, row), status=201)


class OneStatus(PzAPIView):
    access_rule = "custom"

    @transaction.atomic
    def patch(self, request, set_id, status_id):
        row = sets.lock(set_id, request.user.pk)
        sets.change(request.user, row, valid(Status(data=request.data, partial=True)), status_id)
        return Response(sets.report(request.user.pk, row))

    @transaction.atomic
    def delete(self, request, set_id, status_id):
        row = sets.lock(set_id, request.user.pk)
        sets.delete_status(request.user, row, status_id, **valid(Delete(data=request.query_params)))
        return Response(status=204)


class Reorder(PzAPIView):
    access_rule = "custom"

    @transaction.atomic
    def put(self, request, set_id):
        row = sets.lock(set_id, request.user.pk)
        sets.order(row, valid(Order(data=request.data))["statuses"])
        return Response(sets.report(request.user.pk, row))


def _answer(user, project_id, collection):
    may = access.can(user.id, PROJECT_MANAGE, {PROJECT: project_id})
    return Response({"set": sets.report(user.id, collection), "can": ["use_another"] if may else []})


class UseSet(PzAPIView):
    access_rule = "custom"

    def get(self, request, project_id):
        return _answer(request.user, project_id, sets.current(request.user.id, project_id))

    @transaction.atomic
    def put(self, request, project_id):
        sets.current(request.user.id, project_id, writing=True)
        data = valid(Confirm(data=request.data))
        target = sets.destination(project_id, data["set"])
        collection = sets.switch(request.user, project_id, target, data["token"], data["map"])
        return _answer(request.user, project_id, collection)


class Preview(PzAPIView):
    access_rule = "custom"

    def get(self, request, project_id):
        current = sets.current(request.user.id, project_id, writing=True)
        data = valid(Selection(data=request.query_params))
        target = sets.destination(project_id, data["set"])
        return Response(sets.preview(request.user.id, project_id, current, target))
